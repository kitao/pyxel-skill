"""Exercise the local guide in a game environment with Pyxel alone."""

import os
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent


def _game_runner(tmp_path):
    env = {
        **os.environ,
        "SDL_AUDIODRIVER": "dummy",
        "SDL_VIDEODRIVER": "dummy",
        "TMPDIR": str(tmp_path),
        "TMP": str(tmp_path),
        "TEMP": str(tmp_path),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)

    def game(*args):
        return subprocess.run(
            [
                "uv", "run", "--no-project", "--isolated", "--python", sys.executable,
                "--with", "pyxel==3.0.3", "python", *args,
            ],
            cwd=tmp_path, env=env, text=True, capture_output=True, check=True, timeout=120,
        ).stdout.strip()

    return game


def _python_blocks(reference):
    return re.findall(r"```python\n(.*?)\n```", (ROOT / "references" / reference).read_text(), re.S)


def test_local_guide_without_server(tmp_path):
    game = _game_runner(tmp_path)
    game(
        "-c",
        "from importlib.util import find_spec; from pathlib import Path; import shutil, pyxel; "
        "assert not any(find_spec(pkg) for pkg in ('mcp', 'pyxel_mcp', 'PIL')); "
        "p = Path(pyxel.__file__).parent / 'examples/assets/platformer.pyxres'; "
        "shutil.copy(p, 'platformer.pyxres')",
    )
    [sample] = [code for code in _python_blocks("local.md") if "tilemaps" in code]
    script = tmp_path / "inspect_tile.py"
    script.write_text(sample)
    assert game(str(script), "platformer.pyxres") == "0 0 7 0 000000"

    output = game(str(ROOT / "examples/check_star_bell.py")).splitlines()
    assert output[-2:] == ["Right on 32 -> HIT, score 1", "Right on 36 -> LATE, score 0"]
    folder = Path(output[-3])
    assert folder.parent == tmp_path.resolve()
    with Image.open(folder / "bell.png") as sheet:
        assert sheet.size == (64, 16)
    with Image.open(ROOT / "assets/star-bell.png") as reference:
        for press in (32, 36):
            with Image.open(folder / f"press-{press}-22.png") as start:
                assert start.convert("RGB").tobytes() == reference.convert("RGB").tobytes()
    with Image.open(folder / "press-32-36.png") as hit, Image.open(folder / "press-36-36.png") as miss:
        assert hit.convert("RGB").getpixel((84, 60)) == (233, 195, 91)
        assert hit.convert("RGB").tobytes() != miss.convert("RGB").tobytes()


def test_sound_guide_keeps_the_music_going(tmp_path):
    channels, borrow, effects, music = _python_blocks("sound.md")
    script = tmp_path / "sound_guide.py"
    script.write_text(f"""
import pyxel

pyxel.init(8, 8, fps=30, headless=True)
{effects}
{music}
lengths = [pyxel.sounds[i].total_sec() for i in (10, 11, 12)]
assert max(lengths) - min(lengths) < 0.01, lengths
assert abs(pyxel.sounds[0].total_sec() - 0.1) < 0.01

def after_effect(play):
    pyxel.playm(0, loop=True)
    play()
    for _ in range(30):
        pyxel.flip()
    return [pyxel.play_pos(ch) is not None for ch in range(4)]

JUMP = 0
def documented():
    exec({borrow!r})
assert after_effect(documented) == [True, True, True, False]
assert after_effect(lambda: pyxel.play(2, JUMP)) == [True, True, False, False]

assert len(pyxel.channels) == 4 and pyxel.channels[0].gain == 0.125
{channels}
assert len(pyxel.channels) == 6 and pyxel.channels[5].gain == 0.125
pyxel.sounds[1].set("c3c3", "t", "7", "n", 120)
pyxel.playm(0, loop=True)
pyxel.play(4, 1)
pyxel.play(5, 1)
for _ in range(10):
    pyxel.flip()
assert [pyxel.play_pos(ch) is not None for ch in range(6)] == [True, True, True, False, True, True]
print("ok")
""")
    assert _game_runner(tmp_path)(str(script)) == "ok"


def test_builtin_font_skips_japanese_and_a_loaded_font_draws_it(tmp_path):
    script = tmp_path / "text_guide.py"
    script.write_text("""
from pathlib import Path
import pyxel

font_file = Path(pyxel.__file__).parent / "examples/assets/umplus_j10r.bdf"
pyxel.init(32, 12, headless=True)
font = pyxel.Font(str(font_file))

def ink(font=None):
    pyxel.cls(0)
    pyxel.text(0, 0, "\u5f97\u70b9", 7, font)
    return sum(pyxel.pget(x, y) == 7 for x in range(32) for y in range(12))

print(ink(), ink(font) > 0, font.text_width("\u5f97\u70b9"))
""", encoding="utf-8")
    assert _game_runner(tmp_path)(str(script)) == "0 True 20"


def test_cube_guide_shading_choices(tmp_path):
    guide = (ROOT / "references/cube.md").read_text()
    [setup] = [code for code in re.findall(r"```python\n(.*?)\n```", guide, re.S) if "Shading(" in code]
    [solid] = re.findall(r"`(shading\[3, 6\] = .*?)`", guide)
    script = tmp_path / "shading_guide.py"
    script.write_text(f"""
import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3

pyxel.init(40, 40, headless=True)

class Shape(Node):
    def __init__(self, draw):
        super().__init__()
        self.paint = draw

    def on_draw(self):
        self.paint(self)

def colors(draw, edit=False, overhead=False):
    root = Shape(draw)
    root.camera = Camera()
    root.camera.transform = Mat4.look_at(Vec3(0, 30, 30), Vec3.ZERO)
    root.camera.clear_color = 0
{chr(10).join("    " + line for line in setup.splitlines())}
    if overhead:
        root.shading.direction = Vec3(0, -1, 0)
    shading = root.shading
    if edit:
        {solid}
    root.draw(0, 0, 40, 40)
    return {{pyxel.pget(x, y) for x in range(16, 24) for y in range(17, 23)}}

def floor(node):
    node.box(Mat4.IDENTITY, Vec3(40, 1, 40), 3)

def flat(node):
    node.shaded(False)
    floor(node)

def turned(shape, angle):
    return lambda node: getattr(node, shape)(Mat4.IDENTITY.rotate_x(angle), 40, 40, 3)

assert 11 in colors(floor)
assert colors(flat) == {{3}}
assert colors(floor, edit=True) == {{3}}
up = colors(turned("rect", 90), overhead=True)
assert up == colors(turned("elli", -90), overhead=True) == {{11}}
down = colors(turned("rect", -90), overhead=True)
assert down == colors(turned("elli", 90), overhead=True) == {{1, 3}}
for name in ("up", "right", "forward"):
    try:
        setattr(Node(), name, 1)
    except AttributeError:
        continue
    raise AssertionError(name)
print("ok")
""")
    assert _game_runner(tmp_path)(str(script)) == "ok"


def test_delayed_bot_finds_the_edge_of_the_timing_window(tmp_path):
    [bot] = [code for code in _python_blocks("local.md") if "deque" in code]
    script = tmp_path / "bot.py"
    script.write_text(f"import sys; sys.path.insert(0, {str(ROOT / 'examples')!r})\n{bot}")
    assert _game_runner(tmp_path)(str(script)).splitlines() == ["0 3", "3 3", "4 0"]


def test_headless_loop_needs_flip_and_a_single_init(tmp_path):
    script = tmp_path / "loop.py"
    script.write_text("""
import pyxel

pyxel.init(8, 8, headless=True)

def presses(flip):
    pyxel.set_btn(pyxel.KEY_SPACE, True)
    count = 0
    for _ in range(5):
        count += pyxel.btnp(pyxel.KEY_SPACE)
        if flip:
            pyxel.flip()
    pyxel.set_btn(pyxel.KEY_SPACE, False)
    pyxel.flip()
    return count

print(presses(True), presses(False))
try:
    pyxel.init(8, 8, headless=True)
except BaseException:
    print("rejected")
""")
    assert _game_runner(tmp_path)(str(script)).splitlines() == ["1 5", "rejected"]


def test_design_guide_keeps_the_player_steady_on_screen(tmp_path):
    [documented] = [code for code in _python_blocks("design.md") if "pyxel.camera" in code]
    # Rounding for the camera alone leaves Pyxel to round the sprite its own way.
    separate = documented.replace("blt(px,", "blt(player_x,")
    assert separate != documented
    script = tmp_path / "steady.py"
    script.write_text(f"""
import pyxel

pyxel.init(80, 16, headless=True)
pyxel.images[0].rect(0, 0, 16, 16, 7)
player_y = 0

for code in ({documented!r}, {separate!r}):
    seen = set()
    for step in range(1, 61):
        player_x = step * 1.5
        pyxel.cls(0)
        exec(code)
        pyxel.camera()
        seen.add(next(x for x in range(80) if pyxel.pget(x, 8) == 7))
    print(sorted(seen))
""")
    assert _game_runner(tmp_path)(str(script)).splitlines() == ["[60]", "[60, 61]"]
