---
name: pyxel
description: Create, debug, and playtest Python games made with Pyxel, including Pyxel Cube 3D. Use for gameplay, controls, sound, pixel-art sprites, animation, effects, backgrounds, tilesets, .pyxres assets, and GLB models and motions in Cube.
license: MIT
metadata:
  version: "1.6.2"
  python: ">=3.11"
  pyxel-mcp: ">=1.5.0"
  pyxel: ">=3.0.3"
---

# Pyxel

**Build a game.** Start with one encounter at the intended resolution. Put the player, a choice and its consequence in the same scene. Play it with the normal controls before expanding the level. When the encounter will serve as a visual example, replace its blockout art and finish a representative gameplay frame. Use the [game design guide](references/design.md) for controls, camera, sound and visual feedback. For 3D, use the [Cube guide](references/cube.md) for the scene, camera and models.

**Make game art.** Use [a representative gameplay frame](references/artwork.md) to establish the game's look and choose an art source that can carry it through the set. Use the project's palette or Pyxel's standard 16 colors unless the user requests another palette. For keyed blits, reserve the [transparent index](references/pyxel.md#bring-a-transparent-png-into-an-image-bank) for empty pixels and draw outlines with visible indices. Build [sprites and action sets](references/sprites.md) around a readable pose, time [effects](references/sprites.md#draw-an-effect-around-the-event) to their event, and compose [backgrounds and tilemaps](references/terrain.md) around the playable route. Judge the finished art from the actual rendering at game size, beside the art it will appear with.

**Change an existing game.** Find its entry point, controls, assets and target Pyxel version. Reproduce the behavior through normal input where possible. For a resource question, use the [image, tilemap, palette or audio reader](references/pyxel.md#inspect-the-asset-at-the-right-point) directly. Inspect GLB meshes and motion clips with the [Cube tools](references/cube.md#import-a-model-and-play-its-motions). Replay the affected scene when the answer depends on what the player sees or hears.

## Work with the installed runtime

Use `pyxel_info` to check the server and Pyxel versions and find bundled examples. The bundled command is `uvx --from 'pyxel-mcp>=1.5.0' pyxel-mcp`. It installs Pyxel for the server. Check the game's own dependency before adopting a new API, and verify a pinned project in its own environment.

For an unfamiliar call, ask `lookup_api` for a symbol such as `Image.set` or `cube.Node`. A partial name returns candidates. Look up a match for its declarations. To read a bundled example, append its name from `pyxel_info` to `pyxel://examples/`. To play it, pass its returned file path to `run` so its assets resolve.

## Play the change

Use `validate` for static findings. Use `run` on a trusted entry script to observe the game headlessly. Choose input and a check that could actually fail if the change were broken. Inspect state for a rule, a rendered frame for appearance, and a sequence for timing. For a new game, play through its main interaction. Before sharing a gameplay clip, [review the artwork](references/design.md#draw-for-decisions) in the actual approach, action and aftermath frames.

If an observation contradicts the intended behavior, fix the cause and replay the affected route. The [playtesting guide](references/playtesting.md) includes a runnable example, input timing, state paths, and ways to diagnose a missed event. If MCP is unavailable, use the project's tests and a bounded headless check supported by its Pyxel version. Report how to launch or reproduce the change, what you observed, and any target or behavior that still needs verification.
