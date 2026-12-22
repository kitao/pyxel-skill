"""Exercise the shipped server configuration with Pyxel 3, Cube, and audio."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from packaging.specifiers import SpecifierSet
from PIL import Image, ImageSequence
from skills_ref import read_properties

ROOT = Path(__file__).resolve().parent
GAME = ROOT / "tests" / "fixtures" / "skill_game.py"
CUBE_GAME = ROOT / "tests" / "fixtures" / "cube_game.py"


@pytest.fixture(scope="module")
def server_parameters(tmp_path_factory):
    """A stale server or Pyxel must not override the bundled requirements."""
    sandbox = tmp_path_factory.mktemp("skill-runtime")
    temporary = sandbox / "tmp"
    temporary.mkdir()
    env = {
        **os.environ,
        "UV_TOOL_DIR": str(sandbox / "tools"),
        "UV_TOOL_BIN_DIR": str(sandbox / "bin"),
        "UV_CACHE_DIR": str(sandbox / "cache"),
        "UV_PYTHON": sys.executable,
        "TMPDIR": str(temporary),
        "TMP": str(temporary),
        "TEMP": str(temporary),
        "SDL_VIDEODRIVER": "dummy",
        "SDL_AUDIODRIVER": "dummy",
    }
    for variable in ("PYTHONPATH", "PYTHONHOME", "PYXEL_HEADLESS_STEP"):
        env.pop(variable, None)
    uv = shutil.which("uv")
    assert uv is not None, "Install uv to run the MCP integration tests"
    installation = subprocess.run(
        [uv, "tool", "install", "pyxel-mcp==1.8.1", "--with", "pyxel==3.0.7"],
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert installation.returncode == 0, installation.stderr
    tool_python = Path(env["UV_TOOL_DIR"]) / "pyxel-mcp" / (
        "Scripts/python.exe" if os.name == "nt" else "bin/python"
    )
    installed = subprocess.run(
        [
            str(tool_python),
            "-c",
            "import importlib.metadata as m; "
            "print(m.version('pyxel-mcp'), m.version('pyxel'))",
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert installed.stdout.strip() == "1.8.1 3.0.7"

    config = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]["pyxel"]
    return StdioServerParameters(
        command=config["command"],
        args=config["args"],
        env=env,
        cwd=sandbox,
    )


async def _with_server(parameters, exercise):
    # stdio_client closes the pipes and terminates the child on success or failure.
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=120) as session:
            await session.initialize()
            await exercise(session)


def _run(parameters, exercise):
    asyncio.run(asyncio.wait_for(_with_server(parameters, exercise), timeout=180))


async def _call(session, name, arguments):
    result = await session.call_tool(name, arguments)
    assert not result.is_error, result.content
    data = result.structured_content
    assert data is not None, result.content
    assert data["ok"], data
    assert not data["errors"], data
    return result, data


def test_bundled_server_runs_seeded_input_and_inline_capture(server_parameters):
    async def exercise(session):
        _, info = await _call(session, "pyxel_info", {})
        requirements = read_properties(ROOT).metadata
        assert info["pyxel_mcp_version"] in SpecifierSet(requirements["pyxel-mcp"]), info
        assert info["pyxel_version"] in SpecifierSet(requirements["pyxel"]), info

        assert info["default_clock"] == "step"
        request = {
            "script": str(GAME),
            "frames": 10,
            "random_seed": 7,
            "inputs": [
                {"frame": 0, "buttons": ["KEY_RIGHT"]},
                {"frame": 1, "buttons": ["KEY_RIGHT", "KEY_SPACE"]},
                {"frame": 2, "buttons": ["KEY_RIGHT"]},
            ],
            "until": "x == 4 and presses == 1",
            "snapshots": [
                {
                    "kind": "state",
                    "frame": "end",
                    "attrs": ["x", "presses", "module_random", "pyxel_random"],
                },
                {"kind": "screen_image", "frame": "end", "inline": True, "scale": 2},
            ],
        }
        observations = []
        for _ in range(2):
            response, data = await _call(session, "run", request)
            assert data["exit_status"] == "ok", data
            assert data["clock"] == "step"
            assert data["until_met"] is True, data
            assert data["seeded"] is True, data
            assert data["frame_count"] == 4, data
            state = next(s for s in data["snapshots"] if s["kind"] == "state")
            assert not state["warnings"], state
            assert state["frame"] == 3, state
            assert state["values"]["x"] == 4, state
            assert state["values"]["presses"] == 1, state
            images = [item for item in response.content if item.type == "image"]
            assert len(images) == 1, response.content
            assert images[0].mime_type == "image/png"
            png = base64.b64decode(images[0].data, validate=True)
            assert png.startswith(b"\x89PNG\r\n\x1a\n")
            assert struct.unpack(">II", png[16:24]) == (64, 48)
            image_path = Path(
                next(
                    s["path"]
                    for s in data["snapshots"]
                    if s["kind"] == "screen_image"
                )
            )
            assert image_path.read_bytes() == png
            observations.append((state["values"], png))
        assert observations[0] == observations[1]

    _run(server_parameters, exercise)


def test_cube_input_state_and_rendering(server_parameters, tmp_path):
    async def exercise(session):
        _, info = await _call(session, "pyxel_info", {})
        assert Path(info["cube_stubs_path"]).is_file()
        example = next(e for e in info["examples"] if e["name"] == "cube/c01_hello_cube")
        source = await session.read_resource(f"pyxel://examples/{example['name']}")
        assert source.contents[0].text == Path(example["path"]).read_text()

        _, api = await _call(session, "lookup_api", {"name": "cube.Camera"})
        assert "clear_color" in api["members"]
        assert api["declarations"]

        _, validation = await _call(session, "validate", {"script": str(CUBE_GAME)})
        assert not any(issue["severity"] == "error" for issue in validation["issues"])

        response, data = await _call(session, "run", {
            "script": str(CUBE_GAME),
            "frames": 10,
            "inputs": [{"frame": 0, "buttons": ["KEY_RIGHT"]}],
            "until": "box.transform.pos.x >= 4",
            "snapshots": [
                {"kind": "state", "frame": "end", "attrs": ["box.transform.pos.x"]},
                {"kind": "screen_grid", "frame": "end"},
                {
                    "kind": "screen_image", "frames": [0, 3], "inline": True,
                    "output_pattern": str(tmp_path / "cube-{frame}.png"), "scale": 2,
                },
            ],
        })
        assert data["exit_status"] == "ok", data
        assert data["until_met"] is True, data
        assert data["frame_count"] == 4, data
        state = next(s for s in data["snapshots"] if s["kind"] == "state")
        assert not state["warnings"], state
        assert state["values"]["box.transform.pos.x"] == pytest.approx(4), state
        grid = next(s for s in data["snapshots"] if s["kind"] == "screen_grid")
        # Camera clears to 1; the box draws in 11. This catches an empty viewport.
        assert {color for row in grid["grid"] for color in row} == {1, 11}
        images = [base64.b64decode(item.data) for item in response.content if item.type == "image"]
        assert len(images) == 2, response.content
        assert all(struct.unpack(">II", png[16:24]) == (128, 96) for png in images)
        assert images[0] != images[1], "Moving the Cube node should change its rendered pixels"

    _run(server_parameters, exercise)


def _documented_requests(reference, field, script=None):
    source = (ROOT / "references" / reference).read_text()
    examples = [
        json.loads(block)
        for block in re.findall(r"```json\s*\n(.*?)\n```", source, flags=re.DOTALL)
    ]
    requests = [
        example for example in examples
        if field in example and (script is None or Path(example["script"]).name == script)
    ]
    assert requests, f"No example with {field} in {reference}"
    return requests


async def _platformer(session):
    _, info = await _call(session, "pyxel_info", {})
    return Path(next(e["path"] for e in info["examples"] if e["name"] == "10_platformer"))


@pytest.mark.parametrize("example", _documented_requests("playtesting.md", "inputs", "10_platformer.py"))
def test_documented_platformer_replay(server_parameters, example):
    async def exercise(session):
        script = await _platformer(session)
        assert Path(example["script"]).name == script.name
        request = {**example, "script": str(script)}
        response, moving = await _call(session, "run", request)
        assert moving["exit_status"] == "ok"
        assert moving["until_met"] is True
        state = next(s for s in moving["snapshots"] if s["kind"] == "state")
        assert not state["warnings"]
        assert state["values"]["__main__.player.x"] >= 16
        assert any(item.type == "image" for item in response.content)

        _, idle = await _call(session, "run", {**request, "inputs": []})
        assert idle["exit_status"] == "ok"
        assert idle["until_met"] is False
        state = next(s for s in idle["snapshots"] if s["kind"] == "state")
        assert state["values"]["__main__.player.x"] == 0

    _run(server_parameters, exercise)


@pytest.mark.parametrize("example", _documented_requests("pyxel.md", "target"))
def test_documented_resource_audio_returns_inline_wav(server_parameters, example):
    async def exercise(session):
        resource = (await _platformer(session)).parent / "assets" / "platformer.pyxres"
        assert Path(example["script"]).suffix == resource.suffix
        response, data = await _call(session, "read_audio", {**example, "script": str(resource)})
        audio = next(item for item in response.content if item.type == "audio")
        assert audio.mime_type == "audio/wav"
        assert base64.b64decode(audio.data, validate=True) == Path(data["path"]).read_bytes()
        assert data["peak_amplitude"] > 0
        assert data["duration_seconds"] > 0
        with wave.open(data["path"], "rb") as wav:
            assert wav.getnframes() > 0
            assert wav.getframerate() == data["sample_rate"]
            assert wav.getnchannels() == data["channels"]

    _run(server_parameters, exercise)


@pytest.mark.parametrize("example", _documented_requests("pyxel.md", "tilemap"))
def test_documented_tile_selection_matches_its_source_art(server_parameters, example):
    async def exercise(session):
        directory = (await _platformer(session)).parent
        resource = directory / "assets" / Path(example["script"]).name
        request = {**example, "script": str(resource)}
        response, row = await _call(session, "read_tilemap", request)
        assert any(item.type == "image" for item in response.content)
        x, y, w, h = request["bbox"]
        assert row["sampled_region"] == {"x": x, "y": y, "w": w, "h": h}
        assert len(row["tiles"]) == h
        assert all(len(line) == w for line in row["tiles"])
        u, v = row["tiles"][0][0]

        _, cell = await _call(session, "read_tilemap", {**request, "bbox": [x, y, 1, 1]})
        _, sprite = await _call(session, "read_image", {
            "script": str(resource), "image": row["imgsrc"],
            "x": 8 * u, "y": 8 * v, "w": 8, "h": 8, "inline": True,
        })
        _, diff = await _call(session, "diff_frames", {
            "frame_a": cell["rendered"], "frame_b": sprite["rendered"],
        })
        assert diff["identical"] is True

    _run(server_parameters, exercise)


def test_bundled_platformer_art_review(server_parameters, tmp_path):
    async def exercise(session):
        directory = (await _platformer(session)).parent
        resource = directory / "assets" / "platformer.pyxres"
        source = tmp_path / "player.png"
        review = tmp_path / "player-review.png"
        _, strip = await _call(session, "read_image", {
            "script": str(resource), "image": 0, "x": 0, "y": 16, "w": 24, "h": 8,
            "render_path": str(source),
        })
        assert Path(strip["rendered"]) == source
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "review_art.py"), "sprites", str(source),
             "--size", "8", "8", "--frames", "0", "1", "--loop", "--colkey", "2",
             "--output", str(review)],
            capture_output=True, text=True, timeout=15,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert review.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    _run(server_parameters, exercise)


@pytest.mark.parametrize("source_format", ["rgba", "rgb16-trns"])
def test_documented_png_import_preserves_holes_and_black_ink(server_parameters, tmp_path, source_format):
    from PIL import Image

    # Both source pixels map to black in Pyxel. Only the first is transparent.
    source = tmp_path / "actor.png"
    if source_format == "rgba":
        png = Image.new("RGBA", (2, 1), (0, 0, 0, 0))
        png.putpixel((1, 0), (0, 0, 0, 255))
        png.save(source)
    else:
        from test_art_review import write_png_tile

        row = bytes.fromhex("0000 0000 0001 0000 0000 0000") * 4
        write_png_tile(source, 16, 2, row, key=(0, 0, 1))
    guide = (ROOT / "references" / "pyxel.md").read_text()
    recipe = next(code for code in re.findall(r"```python\n(.+?)\n```", guide, re.DOTALL)
                  if "actor-for-bank.png" in code)
    pack_script = tmp_path / "pack_sprite.py"
    pack_script.write_text(recipe)
    subprocess.run([sys.executable, str(pack_script), str(ROOT)], cwd=tmp_path.parent, check=True, timeout=15)

    script = tmp_path / "import_game.py"
    script.write_text(
        "from pathlib import Path\n"
        "import pyxel\n"
        "pyxel.init(4, 1)\n"
        "bank = pyxel.images[0]\n"
        "bank.load(0, 0, str(Path(__file__).with_name('actor.png')))\n"
        "bank.load(2, 0, str(Path(__file__).with_name('actor-for-bank.png')))\n"
        "def draw():\n"
        "    pyxel.cls(5)\n"
        "    pyxel.blt(0, 0, 0, 0, 0, 4, 1, 2)\n"
        "pyxel.run(lambda: None, draw)\n"
    )

    async def exercise(session):
        _, run = await _call(session, "run", {
            "script": str(script), "frames": 1,
            "snapshots": [{"kind": "screen_grid", "frame": "end", "bbox": [0, 0, 4, 1]}],
        })
        assert run["exit_status"] == "ok"
        assert run["snapshots"][0]["grid"] == [[0, 0, 5, 0]]

    _run(server_parameters, exercise)


def test_handbell_can_swing_again_in_the_opposite_direction(server_parameters):
    async def exercise(session):
        frames = [3, 4, 5, 6, 13, 19, 20, 21, 22, 28]
        _, run = await _call(session, "run", {
            "script": str(ROOT / "examples" / "handbell.py"), "frames": 29,
            "inputs": [
                {"frame": 0, "buttons": ["KEY_SPACE"]},
                {"frame": 15, "buttons": ["KEY_LEFT"]},
                {"frame": 16, "buttons": ["KEY_SPACE"]},
            ],
            "snapshots": [
                {"kind": "screen_grid", "frames": frames, "bbox": [13, 8, 22, 1]},
                {"kind": "state", "frame": "end", "attrs": ["tick", "facing"]},
            ],
        })
        assert run["exit_status"] == "ok"
        grids = {s["frame"]: s["grid"][0] for s in run["snapshots"] if s["kind"] == "screen_grid"}
        for frame in frames:
            assert (grids[frame][0] == 10) == (frame in (20, 21))
            assert (grids[frame][-1] == 10) == (frame in (4, 5))
        state = next(s for s in run["snapshots"] if s["kind"] == "state")
        assert not state["warnings"]
        assert state["values"] == {"tick": None, "facing": -1}

    _run(server_parameters, exercise)


def test_script_audio_tracker_fields(server_parameters, tmp_path):
    async def exercise(session):
        output = tmp_path / "sound.wav"
        _, data = await _call(session, "read_audio", {
            "script": str(GAME), "target": {"sound": 0}, "output_path": str(output),
        })
        assert Path(data["path"]) == output.resolve()
        assert [note["note"] for note in data["notes"]] == ["C2", "D2", "E2", "rest"]
        assert [note["tone"] for note in data["notes"]] == ["t", "p", "t", "p"]
        assert [note["volume"] for note in data["notes"]] == [1, 7, 1, 7]
        assert [note["effect"] for note in data["notes"]] == ["n", "h", "q", "n"]

    _run(server_parameters, exercise)


STAR_BELL = ROOT / "examples" / "star_bell.py"


def test_documented_strike_before_and_after_drawing(server_parameters):
    [request] = _documented_requests("playtesting.md", "inputs", STAR_BELL.name)
    [trace] = _documented_requests("playtesting.md", "trace")

    async def exercise(session):
        args = {**request, **trace, "script": str(STAR_BELL)}
        response, data = await _call(session, "run", args)
        assert data["until_met"] and not data["until_unresolved_frames"]
        [point] = data["trace"]
        assert point["hits"] == 1
        [event] = point["events"]
        assert event["frame"] == 36 and event["completed"]
        assert event["values"] == {"age": 36, "self.score": 0, "self.swing": 4}
        states = [s for s in data["snapshots"] if s["kind"] == "state"]
        assert [(s["frame"], s["values"]["swing"], s["values"]["score"]) for s in states] == [
            (34, 2, 0), (35, 3, 0), (36, 4, 1)
        ]
        captures = [s for s in data["snapshots"] if s["kind"] == "screen_image"]
        assert [s["frame"] for s in captures] == [34, 35, 36]
        assert [Path(s["path"]).read_bytes() for s in captures] == [
            base64.b64decode(item.data) for item in response.content if item.type == "image"
        ]

    _run(server_parameters, exercise)


def test_star_bell_press_window_and_wrong_side(server_parameters):
    async def exercise(session):
        for frame, key, expected in (
            (28, "KEY_RIGHT", "EARLY"),
            (29, "KEY_RIGHT", "HIT"),
            (35, "KEY_RIGHT", "HIT"),
            (36, "KEY_RIGHT", "LATE"),
            (32, "KEY_LEFT", "OTHER SIDE"),
        ):
            _, result = await _call(session, "run", {
                "script": str(STAR_BELL), "frames": 48,
                "inputs": [{"frame": frame, "buttons": [key]}],
                "snapshots": [{"kind": "state", "frame": "end", "attrs": ["result", "score"]}],
            })
            assert result["snapshots"][0]["values"] == {
                "result": expected, "score": int(expected == "HIT"),
            }, (frame, key)

    _run(server_parameters, exercise)


def test_star_bell_play_through_and_retry(server_parameters, tmp_path):
    async def exercise(session):
        frames = [0, 32, 36, 44, 96, 156, 179, 180]
        previews = [22, 32, 36, 39, 44, 92, 96, 179]
        schema = next(t.input_schema for t in (await session.list_tools()).tools if t.name == "run")
        extra = []
        if '"changes"' in json.dumps(schema):
            guide = (ROOT / "references/playtesting.md").read_text()
            [example] = re.findall(r'`(\{"kind":"changes".*?\})`', guide)
            # Keep the inline image budget for the independent reference frames.
            extra.append({
                **json.loads(example), "inline": False,
                "output_pattern": str(tmp_path / "score-{frame}.png"),
            })
        _, data = await _call(session, "run", {
            "script": str(STAR_BELL), "frames": 182, "timeout": 20,
            "inputs": [
                {"frame": 32, "buttons": ["KEY_RIGHT"]},
                {"frame": 92, "buttons": ["KEY_LEFT"]},
                {"frame": 152, "buttons": ["KEY_RIGHT"]},
                {"frame": 180, "buttons": ["KEY_R"]},
            ],
            "snapshots": [
                {"kind": "state", "frames": frames, "attrs": ["score", "result", "swing", "done"]},
                {"kind": "screen_grid", "frames": [0, 32, 36, 92, 180], "bbox": [54, 45, 36, 23]},
                {"kind": "screen_image", "frames": previews, "inline": True},
                *extra,
            ],
        })
        rows = {s["frame"]: s["values"] for s in data["snapshots"] if s["kind"] == "state"}
        grids = {s["frame"]: s["grid"] for s in data["snapshots"] if s["kind"] == "screen_grid"}
        assert [rows[f]["score"] for f in frames] == [0, 0, 1, 1, 2, 3, 3, 0]
        assert rows[32]["swing"] == 0 and rows[44]["swing"] is None
        assert rows[179]["done"] and rows[179]["result"] == "HIT"
        assert rows[0] == rows[180] and grids[0] == grids[180]
        for frame, x in ((32, 81), (92, 62)):
            # Read from each arrow tip inward. One blue pixel separates the
            # white marker from the gold star, even in the mirrored pose.
            row = grids[frame][52 - 45]
            for side in (-1, 1):
                assert [row[x - 54 + side * d] for d in (5, 4, 3, 0)] == [7, 5, 10, 7]
        assert grids[36][60 - 45][84 - 54] == 10  # First spark at contact

        stills = {s["frame"]: s["path"] for s in data["snapshots"] if s["kind"] == "screen_image"}
        assert sorted(stills) == previews
        if extra:
            [summary] = [s for s in data["snapshots"] if s["kind"] == "changes"]
            events = [36, 96, 156, 180]
            assert summary["count"] == 4 and not summary["unavailable_frames"]
            assert [e["frame"] for e in summary["events"]] == events
            for e in summary["events"]:
                assert e["values"]["score"] == rows[e["frame"]]["score"]
            images = {s["frame"]: s["path"] for s in summary["images"]}
            assert sorted(images) == [f + offset for f in events for offset in (-1, 0, 1)]
            for f in images.keys() & stills.keys():
                with Image.open(images[f]) as change, Image.open(stills[f]) as actual:
                    assert change.convert("RGB").tobytes() == actual.convert("RGB").tobytes()
        with Image.open(ROOT / "assets/star-bell.png") as picture, Image.open(stills[22]) as game:
            assert picture.size == game.size == (144, 88)
            assert picture.convert("RGB").tobytes() == game.convert("RGB").tobytes()
        # GIF can merge held poses. Match by presentation time, not image number.
        with Image.open(ROOT / "assets/star-bell.gif") as clip:
            assert clip.size == (432, 264)
            elapsed = 0
            for image in ImageSequence.Iterator(clip):
                end = elapsed + image.info["duration"]
                for n in list(stills):
                    if elapsed <= (n + 0.5) * 1000 / 30 < end:
                        with Image.open(stills.pop(n)) as game:
                            expected = game.convert("RGB").resize(clip.size, Image.Resampling.NEAREST)
                            assert image.convert("RGB").tobytes() == expected.tobytes(), n
                elapsed = end
            assert elapsed == 7500 and not stills

    _run(server_parameters, exercise)


def test_star_bell_retry_during_recovery_requires_a_fresh_press(server_parameters):
    async def exercise(session):
        for retry in (False, True):
            inputs = [{"frame": 21, "buttons": ["KEY_RIGHT"]}]
            if retry:
                inputs += [{"frame": 22, "buttons": []}, {"frame": 32, "buttons": ["KEY_RIGHT"]}]
            _, data = await _call(session, "run", {
                "script": str(STAR_BELL), "frames": 44, "inputs": inputs,
                "snapshots": [{"kind": "state", "frames": [31, 32, 40],
                               "attrs": ["score", "swing", "result"]}],
            })
            before, press, after = [s["values"] for s in data["snapshots"]]
            assert before["swing"] == 10
            assert press["swing"] == (0 if retry else 11)
            assert after["score"] == int(retry)
            assert after["result"] == ("HIT" if retry else "EARLY")

    _run(server_parameters, exercise)


def test_star_bell_prompt_ends_with_the_press_window(server_parameters):
    async def exercise(session):
        _, data = await _call(session, "run", {
            "script": str(STAR_BELL), "frames": 41,
            "snapshots": [
                {"kind": "screen_grid", "frames": [35, 36, 40], "bbox": [0, 79, 144, 6]},
                {"kind": "state", "frame": "end", "attrs": ["score", "result"]},
            ],
        })
        on_time, too_late, feedback, end = data["snapshots"]
        assert any(7 in row for row in on_time["grid"])
        assert all(not any(row) for row in too_late["grid"])
        assert any(7 in row for row in feedback["grid"])
        assert end["values"] == {"score": 0, "result": "MISS"}

    _run(server_parameters, exercise)


def test_star_bell_has_three_distinct_audible_cues(server_parameters):
    async def exercise(session):
        recordings = set()
        for slot in range(3):
            response, data = await _call(session, "read_audio", {
                "script": str(STAR_BELL), "target": {"sound": slot}, "inline": True,
            })
            assert data["duration_seconds"] > 0 and data["peak_amplitude"] > 0
            audio = next(item for item in response.content if item.type == "audio")
            recordings.add(base64.b64decode(audio.data, validate=True))
        assert len(recordings) == 3

    _run(server_parameters, exercise)
