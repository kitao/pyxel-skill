# Change Log

## 1.7.2

- Add sound channels for effects when the music needs all four
- Tune a platformer's jump and moving platforms, and keep the player steady on a scrolling screen
- Play a whole round with a bot that reads the game and reacts with a delay
- Check that holding fire or mashing jump does not beat careful play
- Find the license terms inside a BDF font

## 1.7.1

- Use pyxel-mcp 1.8.2 or later for fast headless playtests with frame-synced audio. Local games can keep their own Pyxel version.
- Follow a whole round and its retry with one request, and pick an observation from a table of questions
- Add a sound guide covering channels, effects, generated music and matching each cue to its event
- Explain how to light Cube shapes, keep ground colors solid and mark height and distance
- Load a font for Japanese and other characters the built-in font skips
- Support phones in web builds by reading the virtual gamepad
- Turn the Star Bell keeper toward each star so the cap no longer covers part of the timing marker
- Allow one swing per star in Star Bell so mashing no longer catches them all
- Link to documentation that agents can read without running JavaScript
- Explain how to add a package a game needs to the server

## 1.7.0

- Compare silhouette, line weight, lighting and material at native size with a three-stage pixel art study
- Mark exposed fill, possible double lines and irregular steps in the sprite review, and refine all four handbell poses
- Use pyxel-mcp 1.7.0+ to inspect the lead-up to an event and trace values before a script line runs
- Add Star Bell, a playable timing example with an editable sprite sheet, sound cues, feedback for missed presses and a retry
- Run a headless hit and miss, export the sprite sheet and inspect a resource using Pyxel alone
- Include the official Pyxel icon in the Claude Code plugin
- Compare nearby inputs and verify action recovery, score changes and resets in play
- Clarify how to inspect computed Cube transforms and distinguish audio triggers from playback
- Check indexed and 16-bit PNG transparency, locate the first affected pixel within a cell and preserve previous reviews on save errors

## 1.6.2

- Add guides for choosing an art source, sprites and action sets, and backgrounds and tilemaps
- Bundle a Pillow-based PNG review tool for animation cells, palette and transparency, 8×8 tile patches, and local scene changes
- Add a 16×16 handbell example with an editable bitmap sheet, and a 144×88 station scene that places it beside generated scenery
- Document importing transparent PNGs into image banks, saving a custom palette beside its resource, and drawing each tile orientation
- Check timed actions from the player's input to the effect and its sound, and review gameplay frames before sharing a clip

## 1.6.1

- Use Pyxel's standard 16 colors by default for new artwork and review small sprites and scenery at their in-game size
- Check sprite proportions, outlines, and animation poses in the scene and at game speed
- Expand Cube guidance for GLB export, motion playback, and the optional one-pixel model outline in Pyxel 3.0.4+

## 1.6.0

- Target pyxel-mcp 1.5.0+ and Pyxel 3.0.3+ with installed API lookup and direct resource inspection
- Organize the skill around making a game, reproducing a bug, and inspecting an asset
- Add a replayable playtest using the bundled platformer, input timing, and module-level state
- Cover static screens, manual frame loops, tile selections, inline audio, and target-specific checks

## 1.5.0

- Require pyxel-mcp 1.4.0+ and its Pyxel 3.0.1+ runtime
- Add Pyxel Cube guidance for scenes, cameras, GLB assets, collisions, and observation
- Document Pyxel 3 migration, palette replacement, and MML inspection limits
- Verify 2D input, Cube rendering and state, and audio against the published server

## 1.4.3

- Link to the Pyxel website at kitao.dev/pyxel/
- Update plugin author and marketplace owner links to kitao.dev

## 1.4.2

- Require pyxel-mcp 1.3.1 for corrected audio note metadata
- Enforce the minimum MCP version even with an older installed uv tool
- Complete MCP registration and restart instructions across install paths
- Test the bundled server and documented API calls against a live server
- Replace fixed presentation recipes with task-specific design guidance
- Consolidate verification and keep broader review coverage conditional
- Check distribution contracts without freezing prose or document layout

## 1.4.1

- Clarify required output patterns for multi-frame screen images
- Explain where inline-image limit notices appear in tool results

## 1.4.0

- Require pyxel-mcp 1.3 and look at frames through inline screen images
- Add references/design.md with presentation and game-feel defaults
- Ship a Claude Code plugin manifest that bundles the pyxel-mcp server
- Declare `compatibility` in the frontmatter per the Agent Skills spec
- Document relative asset paths, stall detection, and `until_met` values
- Validate the skill against the Agent Skills specification in CI

## 1.3.0

- Target the eight-tool pyxel-mcp 1.2 contract and drop `read_animation`
- Move Pyxel notes and strict mode under references/

## 1.2.0

- Teach until-based runs and the validation pattern catalog
- Add the `npx skills add` install path and project-scoped install guards
- Add content tests and CI

## 1.1.0

- Refresh the workflow for pyxel-mcp 1.0
- Replace the staged pipeline with one lightweight loop plus strict mode
- Guard the skill's role boundary against server plumbing

## 1.0.0

- Align with pyxel-mcp 0.9.1 and remove duplicated MCP instructions
