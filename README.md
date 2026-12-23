# pyxel-skill

[![Tests](https://img.shields.io/github/actions/workflow/status/kitao/pyxel-skill/test.yml?branch=main&label=tests)](https://github.com/kitao/pyxel-skill/actions/workflows/test.yml)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-spec_compliant-blue)](https://agentskills.io/specification)
[![License](https://img.shields.io/github/license/kitao/pyxel-skill)](LICENSE)

An [Agent Skill](https://agentskills.io) for making and playtesting [Pyxel](https://kitao.dev/pyxel/) games in Python, from animated sprites and tilemaps to Pyxel Cube scenes. With [pyxel-mcp](https://github.com/kitao/pyxel-mcp), an agent can try a move, see what happened before the screen changed and play the same move again after a fix.

![Star Bell gameplay. Three timed swings catch falling stars on alternating sides.](assets/star-bell.gif)

In [Star Bell](examples/star_bell.py), the bell takes four frames to swing. The arrows show where the star should be when you press. The [playtesting guide](references/playtesting.md#compare-nearby-attempts) follows the press through the swing, the score change and a retry.

## Install

### Claude Code plugin

```bash
claude plugin marketplace add kitao/pyxel-skill
claude plugin install pyxel@pyxel-skill
```

The plugin includes both the skill (`/pyxel:pyxel`) and the `pyxel` MCP server configuration. The server uses `uvx`, provided by [uv](https://docs.astral.sh/uv/).

### Other skill installations

With the skills CLI, run the following command and choose your client.

```bash
npx skills add kitao/pyxel-skill
```

For manual installation, clone this repository into your client's skills directory under the name `pyxel`, or symlink a shared clone there. For example, for Codex:

```bash
git clone https://github.com/kitao/pyxel-skill.git "${CODEX_HOME:-$HOME/.codex}/skills/pyxel"
```

### Using the skill on its own

The guides, examples and PNG review tool work without an MCP server. To try a [headless playtest](references/local.md), use a Python environment with Pyxel installed. From the skill folder, run:

```bash
python examples/check_star_bell.py
```

The check compares a hit with a late swing. It prints the folder containing the native screenshots and the four-pose sheet. The [sprite review](references/sprites.md#inspect-the-sheet-and-the-scene) uses Pillow and can run separately.

### Optional MCP setup

If your client already lists the bundled `pyxel` server, use that registration. Otherwise register the following stdio command with your client.

```bash
uvx --from "pyxel-mcp>=1.8.2" pyxel-mcp
```

For Codex CLI, the registration command is:

```bash
codex mcp add pyxel -- uvx --from "pyxel-mcp>=1.8.2" pyxel-mcp
```

Append `install` to the server command to print configuration examples for other clients. Keep the version requirement in the command you register. Restart your client and call `pyxel_info`. The server needs Python 3.11+ and installs Pyxel 3.0.8 or later for fast headless runs. The Python environment you use to launch your game is separate.

If the installed versions are too old, update the plugin or existing server registration, refresh the packages, and restart the client.

```bash
uvx --refresh-package pyxel-mcp --refresh-package pyxel --from "pyxel-mcp>=1.8.2" pyxel-mcp install
```

## Try it

- “Build a Pyxel game where I collect falling stars. Make the stars readable against the night sky and show me a frame from a catch.”
- “Draw a four-pose walk for my 16×16 courier, then check the feet while crossing the cobblestones.”
- “When I scroll, my score disappears. Reproduce it, fix it, and check the HUD while I'm moving.”
- “Show me eight tiles starting at (0, 17) in tilemap 0 of the bundled platformer. Which image bank do they use?”

Try `python examples/star_bell.py` with Pyxel installed. Press the indicated arrow key when the falling star reaches the mark. You get one swing per star. Try to catch all three, then press R to retry. The bundled server advances the game and its audio together without waiting between frames.

To see a complete 16×16 action, run `python examples/handbell.py` in a checkout with Pyxel installed. Press Space to swing and use Left or Right to turn. The [example](examples/handbell.py) draws four poses from the same origin and plays the bell on the strike. Its [editable sheet](examples/handbell.txt) uses index 2 for transparency and index 0 for the visible black outline.

The [skill](SKILL.md) links to guides for [choosing and preparing artwork](references/artwork.md), [game design](references/design.md), [sprites and action sets](references/sprites.md), [backgrounds and tilemaps](references/terrain.md), [2D graphics, text and sharing](references/pyxel.md), [music and sound effects](references/sound.md), [Cube](references/cube.md), and [playtesting](references/playtesting.md). The [PNG review tool](scripts/review_art.py) compares animation cells, checks palette and transparency, assembles 8×8 tiles into a test patch and spots unexpected changes around a moving sprite.

## Development

```bash
pip install pytest 'Pillow>=10' skills-ref uv 'mcp>=2,<3'
pytest -q
```

The integration tests need network access. They start the bundled server in an isolated uv tool directory containing an older installation and exercise the documented requests against published packages. For the distribution and PNG review checks alone, use `pytest -q test_skill_content.py test_art_review.py`.

Run `agentskills validate /path/to/skills/pyxel` on an installation named `pyxel`, and `claude plugin validate .` for the plugin manifest.

## Compatibility

The Pyxel column applies to local games. The bundled MCP server installs its own Pyxel dependency. The PNG review script needs Python 3.11+ and Pillow 10+.

| pyxel-skill | pyxel-mcp | Pyxel | Python |
|---|---|---|---|
| 1.7.2 | >= 1.8.2 | >= 3.0.3 | >= 3.11 |
| 1.7.1 | >= 1.8.2 | >= 3.0.3 | >= 3.11 |
| 1.7.0 | >= 1.7.0 | >= 3.0.3 | >= 3.11 |
| 1.6.2 | >= 1.5.0 | >= 3.0.3 | >= 3.11 |
| 1.6.1 | >= 1.5.0 | >= 3.0.3 | >= 3.11 |
| 1.6.0 | >= 1.5.0 | >= 3.0.3 | >= 3.11 |
| 1.5.0 | >= 1.4.0 | >= 3.0.1 | >= 3.11 |
| 1.4.3 | >= 1.3.1 | >= 2.9.6 | >= 3.11 |
| 1.4.2 | >= 1.3.1 | >= 2.9.6 | >= 3.11 |
| 1.4.1 | >= 1.3.0 | >= 2.9.6 | >= 3.11 |
| 1.4.0 | >= 1.3.0 | >= 2.9.6 | >= 3.11 |
| 1.3.0 | >= 1.2.0 | >= 2.9.6 | >= 3.11 |

See the [migration notes](references/pyxel.md#move-an-older-project-to-pyxel-3) before upgrading a Pyxel 2 project. See [CHANGELOG.md](CHANGELOG.md) for the skill's version history.

The 2D art workflows draw on [Agent Sprite Forge](https://github.com/0x0funky/agent-sprite-forge/tree/v0.7.0), adapted for Pyxel image banks, palette indices and tilemaps.

## License

[MIT](LICENSE)
