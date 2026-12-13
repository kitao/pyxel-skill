"""Exercise the local guide in a game environment with Pyxel alone."""

import os
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent


def test_local_guide_without_server(tmp_path):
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

    game(
        "-c",
        "from importlib.util import find_spec; from pathlib import Path; import shutil, pyxel; "
        "assert not any(find_spec(pkg) for pkg in ('mcp', 'pyxel_mcp', 'PIL')); "
        "p = Path(pyxel.__file__).parent / 'examples/assets/platformer.pyxres'; "
        "shutil.copy(p, 'platformer.pyxres')",
    )
    [sample] = re.findall(r"```python\n(.*?)\n```", (ROOT / "references/local.md").read_text(), re.S)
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
