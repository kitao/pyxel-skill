# Pyxel Cube

Cube renders a 3D scene into the Pyxel screen. For a first scene, find `cube/c01_hello_cube` in `pyxel_info.examples`. Read `pyxel://examples/cube/c01_hello_cube` or run its returned path. For geometry built in code, see `cube/c03_custom_shapes`. `lookup_api` lists the members of a class such as `cube.Camera` by name. Ask for one member, such as `cube.Node.box`, to see its arguments, or read the whole stub file at `pyxel_info.cube_stubs_path`. The [Cube user guide](https://github.com/kitao/pyxel/blob/main/docs/user-guide-cube.md) and [API reference](https://github.com/kitao/pyxel/blob/main/docs/api-reference-cube.md) explain the behavior.

## Put the scene on screen

Choose a camera that shows what the player needs to judge. Play one interaction from that view at the intended resolution. For a jump, for example, can the player see the landing surface and tell when the character reaches it? Height and distance are hard to read from a model alone. Mark them on the ground with a shadow under a floating object, a ring as wide as the pickup radius, or a line of fixed length in the direction of travel.

If a model blends into the background, try setting `outline` on its root node (Pyxel 3.0.4+). The palette index gives the group a one-pixel outline around its combined silhouette. Compare the moving model with and without the outline from the gameplay camera, especially where thin parts overlap.

- Import from `pyxel.cube`. Attach child nodes with `add_child`. A `Node` subclass calls `super().__init__()` and implements `on_update` or `on_draw` as needed. Call the scene root's `update()` once per game update. It also updates its children.
- Assign a `Camera` to the root. Position it with `Mat4.look_at(eye, target)`. Set `camera.clear_color` to fill the viewport or leave it as `None` to draw over existing pixels.
- Call `scene.draw(0, 0, pyxel.width, pyxel.height)` from the app's draw callback. It respects the target's 2D camera, clip, palette remapping, and dithering. Reset any settings that belong only to the world before drawing a screen-space HUD.
- Draw geometry inside a node's `on_draw`, for example `self.box(Mat4.IDENTITY, Vec3(8, 8, 8), 11)`. Cube uses +Y up, −Z forward, and degrees. Node transforms are parent-relative. Assign the result of a transform operation, since vectors, matrices, and quaternions are immutable.
- Choose field names that `Node` does not use. Assigning `self.up`, `self.right` or `self.forward` raises an error, and a field called `text` or `line` replaces the drawing method.

If a moving node is missing on screen, inspect a numeric component such as `box.world_transform.pos.x` and a rendered frame at the same moment. For a computed transform, request an explicit `state.frame` or `frame: "end"`. Stored history can omit native properties. Follow local position, world position and the rendered silhouette together. If only the world position drifts, check the ancestor transforms. If the world position is right, check the camera direction, near plane, viewport and inherited visibility. A node's `visible` flag affects drawing while `active` controls updates, motions, and physics. For frame-rate work, measure the scene at the intended resolution on the target device.

## Light the shapes

Without a `Shading`, every face of a box has the same color and the form reads as a flat silhouette. Assign one to the root. Children inherit it unless they have their own.

```python
root.shading = Shading(pyxel.colors)
root.shading.direction = Vec3(0.4, -1, -0.5)  # the way the light travels
```

Each color gets eight levels from dark to bright, and level 5 is the original color. Other levels can use a neighboring color or a checkerboard of two. A large floor facing the light shows this at once: green 3 turns into 11 or a pattern of 3 and 11, and trees in the same green disappear into it. Look for it in the first frame.

- For ground, water and glowing objects, call `self.shaded(False)` in `on_draw` before the shape to keep the exact color. It lasts until the end of that call.
- To keep some shading, edit the table. `shading[3, 6] = shading[3, 7] = (3, 3)` holds green at its own color in full light. Give the ground its own `Shading` if other objects still need the brighter levels.
- A flat `rect` or `Primitive.plane` is lit on one side. Turned by `rotate_x(90)` it faces up, and by `rotate_x(-90)` it takes the darkest level under an overhead light. An `elli` is the other way around.
- In a `Primitive` built from vertices, counterclockwise triangles face the viewer. By default the others are skipped, which looks like a hole.

## Import a model and play its motions

In `cube/c04_mesh_and_motion`, `Mesh.from_glb` loads the asset and `Node.from_mesh(mesh)` creates an instance. Reuse the mesh for other instances. If the project has a custom palette, set it before import. Check the model's silhouette and colors from the gameplay camera.

For an animated model, pass the game's FPS to `Mesh.from_glb` to preserve the authored timing. Find the desired clip in `mesh.motions` and call `actor.play_motion(clip)` on that mesh's instance when the action starts or changes. Each call restarts playback, and updating the scene advances it. Use `loop=False` for a one-shot action or `actor.apply_motion(clip, frame, loop=False)` to inspect a particular pose. Watch the motion from the gameplay camera through the loop or final pose.

When authoring an animated GLB, keyframe translation, rotation, or scale on separate nodes with pivots at their joints. Export triangles with embedded buffers and textures. Cube ignores skin deformation, rejects files with morph-weight animation, and skips all clips in files that use `KHR_animation_pointer`. For cutouts, use `MASK` and leave a palette index free for transparency. Materials using `BLEND` render opaque. The [Cube user guide](https://github.com/kitao/pyxel/blob/main/docs/user-guide-cube.md#creating-resources-for-cube) gives the Blockbench export settings.

## Handle contacts

For pickups on flat ground, comparing distances in `on_update` can be enough. For solid shapes, start with `cube/c05_3d_collision` for a character or `cube/c06_3d_physics` for physical response. Give each moving body its own collider. Apply visual scaling to a child so the primitive collider and its ancestors retain translation and rotation only.

- Collider velocity is a world-space displacement per update. Mesh colliders serve as terrain. Zero mass affects contact resolution, and a non-mesh collider with assigned velocity can still move.
- In `on_collide(other, contact)`, use the supplied correction for the response your game needs. For solid contact, the suggested push-out is `contact.normal * contact.depth` in world space. Convert it to parent space when applying it to a local transform. The [API reference](https://github.com/kitao/pyxel/blob/main/docs/api-reference-cube.md) documents velocity corrections as well.
- Use `trigger=True` for pickups or goal volumes. Contacts for the current update are already queued. Guard a one-time award and drive the player into the trigger to check both the effect and the score.

For a trigger that awards twice, enter it, remain inside and leave, then enter again. Decide whether the reward belongs to the first contact, each crossing or each update. [Trace the award](playtesting.md#see-what-happened-before-drawing) if it runs in the entry script. A single image can hide multiple contacts in the same update. Check the score again after resetting the scene.
