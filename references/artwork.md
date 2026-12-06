# Making artwork for a Pyxel game

## Establish the look in one gameplay frame

In an existing game, start from a frame and assets that already represent its intended look. In a new game, place a representative actor or prop on its terrain and finish that view at the intended resolution. For a standalone asset, use the supplied peers or intended background when available. Settle the relative scale, palette roles, light direction and treatment of edges in that view. An outlined cast might share one ink index, or use the same rule for choosing darker shades of each material. Scenery can use quieter edges so the playable figures stand out. Keep this view as the visual reference for new characters, items, poses and locations.

Try a proposed style change on the affected group together. When comparing inks, keep the shapes, placement and ground fixed. At 1×, is the smallest important feature visible where it is used, and do related objects still look like a set? If the problem follows a patch of terrain, inspect its texture and contrast before changing the cast. An integer enlargement helps locate the source pixels to edit. Render the edit in the same view and judge it again before using it as a finished example. If you could only verify palette indices or resource loading, report those results and leave visual quality unassessed.

## Choose an art source

Check the client's available tools and any art workflow already configured in the project. An image generator can be built in or reached through a configured CLI or connector. Confirm it supports the requested operation, such as editing an existing picture. Try one representative asset and inspect the file it actually returns before making a batch. If a route is unavailable, reuse the same reference with another available, authorized route.

| Available input or capability | How to make the next asset |
| --- | --- |
| Existing artwork, a sprite sheet or a Pyxel resource | Inspect the actual image and palette. Reuse or edit the relevant art, matching its scale, contours and lighting. Keep the original. |
| An image generator or editor | Check whether it accepts a reference image as well as text. With reference support, pass the chosen picture and a target-size sample when making a related asset. With text-only generation, select one design, then develop the other poses from its actual pixels in an editor or bitmap sheet. |
| File editing and Pyxel, without an image service | Paint on the target grid. In a plain bitmap each cell specifies the final color of one pixel. The [handbell sheet](../examples/handbell.txt) is an editable example. Compose larger scenes from individually drawn terrain and props or use a supplied background. |

If a request depends on a particular illustration or rendering method that is unavailable, say what is missing and what input would enable it. Use simple geometry for a movement mock-up when that is the requested deliverable. When the request calls for finished art, select or draw the actual assets before presenting the game.

## Carry a design between tools

Give the artist or image tool the game's reference frame and the subject at its intended size. Carry the viewpoint, ground line, palette and any transparent index along with the source image when switching tools. A detailed model sheet can guide costume or architecture while the game frame establishes how much detail survives.

Inspect the art after importing it into Pyxel. An outline, eye or joint can disappear when similar colors map to one palette index. Check the identifying features against the reference at the same display size. For a clip, check the actual [gameplay frames](design.md#draw-for-decisions) across the encounter. Record how the artwork was made when comparing results. A change of model, input reference or method affects what the comparison can establish.

## Edit literal pixels in a file

For the first 16 palette indices, Pyxel's own `Image.set` accepts rows of hex digits. An agent that can edit text can change a contour one pixel at a time, render it and inspect it. Store the drawing in a file alongside the game:

```python
from pathlib import Path

rows = Path(__file__).with_name("handbell.txt").read_text(encoding="ascii").splitlines()
pyxel.images[0].set(0, 0, rows)
```

In the example, spaces separate the four poses, `2` is the transparent index passed to `blt`, and `0` is visible black ink. The same rows give the same bank indices regardless of which agent edited them. A project with artwork that uses indices above 15 can keep it in its existing image bank or resource. For an imported bitmap, follow the [PNG and palette guidance](pyxel.md#bring-a-transparent-png-into-an-image-bank).
