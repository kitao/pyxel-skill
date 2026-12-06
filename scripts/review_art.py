# /// script
# requires-python = ">=3.11"
# dependencies = ["Pillow>=10"]
# ///
"""Inspect a native-pixel PNG before import or a region exported by read_image."""

import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont


DEFAULT_COLORS = """
000000 2b335f 7e2072 19959c 8b4852 395c98 a9c1ff eeeeee
d4186c d38441 e9c35b 70c6a9 7696de a3a3a3 ff9798 edc7b0
""".split()
PAPER = (235, 235, 235)
INK = (36, 36, 36)


def read_palette(path):
    colors = path.read_text().split() if path else DEFAULT_COLORS
    if not colors or any(len(color) != 6 for color in colors):
        raise ValueError("expected six hex digits per palette entry")
    return [ImageColor.getrgb("#" + color) for color in colors]


def read_png(path):
    with Image.open(path) as src:
        if src.format != "PNG" or src.is_animated:
            raise ValueError(f"{path.name}: expected a single-frame PNG")
        return src.copy()


def read_atlas(args):
    palette = read_palette(args.palette)
    atlas = read_png(args.source)

    # A PNG palette can be reordered by an image editor. Trust indices only when
    # the used entries agree with the project palette.
    rgb_table = atlas.getpalette("RGB") if atlas.mode == "P" else None
    indexed = rgb_table is not None and all(
        i < len(palette) and tuple(rgb_table[3 * i : 3 * i + 3]) == palette[i]
        for _, i in atlas.getcolors()
    )
    if not indexed:
        atlas = atlas.convert("RGBA")
    w, h = args.size
    if min(w, h) < 1 or atlas.width % w or atlas.height % h:
        raise ValueError("the atlas must contain whole cells of the specified size")
    return atlas, palette


def palette_value(atlas, palette, index, role):
    if index is None:
        return None
    if not 0 <= index < len(palette):
        raise ValueError(f"{role} must be an index in the supplied palette")
    if atlas.mode == "P":
        return index
    rgb = palette[index]
    if palette.count(rgb) > 1:
        raise ValueError(f"duplicate {role} RGB: supply an indexed PNG in project palette order")
    return rgb


def cell_images(atlas, size, ids):
    w, h = size
    cols = atlas.width // w
    count = cols * (atlas.height // h)
    cells = {}
    for i in dict.fromkeys(ids):
        if not 0 <= i < count:
            raise ValueError(f"cell {i} is outside atlas cells 0..{count - 1}")
        x, y = (i % cols) * w, (i // cols) * h
        cells[i] = atlas.crop((x, y, x + w, y + h))
    return cells


def prepare_cells(atlas, size, ids, palette, colkey, outer_ink=None):
    if outer_ink is not None and outer_ink == colkey:
        raise ValueError("--outer-ink must differ from --colkey")
    key = palette_value(atlas, palette, colkey, "colkey")
    ink = palette_value(atlas, palette, outer_ink, "outer ink")
    has_alpha_mask = key is not None and atlas.convert("RGBA").getchannel("A").getextrema()[0] < 255
    cells = cell_images(atlas, size, ids)
    colors = set(palette)
    valid = True
    for index, source in cells.items():
        cell = source.convert("RGBA")
        partial = 0
        collisions = 0
        outside = set()
        for y in range(cell.height):
            for x in range(cell.width):
                r, g, b, a = cell.getpixel((x, y))
                if 0 < a < 255:
                    partial += 1
                if a and (r, g, b) not in colors:
                    outside.add((r, g, b))
                pixel = source.getpixel((x, y)) if source.mode == "P" else (r, g, b)
                if has_alpha_mask and a == 255 and pixel == key:
                    collisions += 1
                if not a or pixel == key:
                    cell.putpixel((x, y), (0, 0, 0, 0))
        cells[index] = cell
        if partial or outside:
            print(f"cell {index}: {partial} partially transparent pixels, "
                  f"{len(outside)} visible colors outside palette")
            valid = False
        if collisions:
            print(f"cell {index}: {collisions} opaque source pixels would disappear with colkey {colkey}")
            valid = False
        if ink is not None:
            valid = inspect_outer_ink(index, source, cell, ink) and valid
    return cells, valid


def inspect_outer_ink(index, source, cell, ink):
    width, height = cell.size
    # Fill transparent ground from beyond the cell. Enclosed holes stay unmarked.
    mask = Image.new("L", (width + 2, height + 2))
    mask.paste(cell.getchannel("A").point(lambda a: 255 if a else 0), (1, 1))
    ImageDraw.floodfill(mask, (0, 0), 128)
    exterior = mask.load()
    pixels = source if source.mode == "P" else cell.convert("RGB")
    count = 0
    missing = []
    for y in range(height):
        for x in range(width):
            if exterior[x + 1, y + 1] != 255:
                continue
            neighbors = (exterior[x, y + 1], exterior[x + 2, y + 1],
                         exterior[x + 1, y], exterior[x + 1, y + 2])
            if 128 in neighbors:
                count += 1
                if pixels.getpixel((x, y)) != ink:
                    missing.append((x, y))
    if not count:
        print(f"cell {index}: empty silhouette")
        return False
    if missing:
        print(f"cell {index}: {len(missing)}/{count} exterior pixels differ from outline ink; "
              f"first at {missing[0]}")
        return False
    return True


def changes(before, after, *, show_stationary=False):
    result = Image.new("RGB", after.size, INK)
    for y in range(after.height):
        for x in range(after.width):
            old, new = before.getpixel((x, y)), after.getpixel((x, y))
            if old == new:
                if show_stationary and new[3]:
                    result.putpixel((x, y), (176, 176, 176))
                continue
            if old[3] == 0:
                color = (96, 216, 166)
            elif new[3] == 0:
                color = (245, 123, 139)
            else:
                color = (243, 200, 91)
            result.putpixel((x, y), color)
    return result


def on_background(cell, bg):
    rgb = bg.copy() if isinstance(bg, Image.Image) else Image.new("RGB", cell.size, bg)
    rgb.paste(cell, mask=cell.getchannel("A"))
    return rgb


def world_changes(before, after, previous_origin, origin):
    # Compare the same world pixels in the window occupied by the current cell.
    aligned = Image.new("RGBA", after.size)
    dx, dy = previous_origin[0] - origin[0], previous_origin[1] - origin[1]
    if abs(dx) < after.width and abs(dy) < after.height:
        aligned.paste(before, (dx, dy))
    return changes(aligned, after, show_stationary=True)


def sprite_sheet(cells, ids, zoom, loop, background, origins):
    w, h = cells[ids[0]].size
    ink_width = max(28, w * zoom)
    if origins:
        font = ImageFont.load_default()
        ink_width = max(ink_width, max(round(font.getlength(f"{x},{y}")) for x, y in origins))
    pitch = ink_width + 8
    large_row = max(12, h * zoom) + 6
    header = 34 if origins else 18
    row_count = 3
    if background is not None:
        row_count += 1
    if origins:
        row_count += 1
    # Two native rows: dark ink can vanish on the dark one, pale ink on the light one.
    block = header + 8 + 2 * (max(12, h) + 6) + large_row * row_count
    cols = min(8, len(ids))
    page = Image.new("RGB", (68 + cols * pitch, block * ((len(ids) + cols - 1) // cols)), PAPER)
    pen = ImageDraw.Draw(page)
    for n, i in enumerate(ids):
        cell = cells[i]
        prev = cells[ids[n - 1]]
        dark = on_background(cell, INK)
        light = on_background(cell, PAPER)
        native = dark if background is None else on_background(cell, background)
        rows = [("1x", 1, native), ("1x light", 1, light),
                ("Light", zoom, light), ("Dark", zoom, dark)]
        if background is not None:
            rows.append(("In scene", zoom, native))
        rows.append(("Changes", zoom, changes(prev, cell) if n or loop else None))
        if origins:
            world = world_changes(prev, cell, origins[n - 1], origins[n]) if n else None
            rows.append(("World", zoom, world))

        left = 68 + n % cols * pitch
        top = n // cols * block
        if n % cols == 0:
            pen.text((3, top + 2), "Cell", fill=INK)
            if origins:
                pen.text((3, top + 16), "World xy", fill=INK)
        pen.text((left, top + 2), str(i), fill=INK)
        if origins:
            x, y = origins[n]
            pen.text((left, top + 16), f"{x},{y}", fill=INK)
        y = top + header
        for label, scale, rgb in rows:
            if n % cols == 0:
                pen.text((3, y), label, fill=INK)
            if rgb is not None:
                page.paste(rgb.resize((w * scale, h * scale), Image.Resampling.NEAREST), (left, y))
            y += max(12, h * scale) + 6
    return page


def read_layout(path):
    rows = [[int(i) for i in line.split()] for line in path.read_text().splitlines() if line.strip()]
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("layout needs rectangular rows of space-separated cell numbers")
    return rows


def tile_patch(cells, layout):
    w, h = cells[layout[0][0]].size
    scene = Image.new("RGBA", (len(layout[0]) * w, len(layout) * h))
    for y, row in enumerate(layout):
        for x, i in enumerate(row):
            scene.paste(cells[i], (x * w, y * h))
    return scene


def review_tiles(args, atlas, palette):
    layout = read_layout(args.layout)
    ids = [i for row in layout for i in row]
    for group in args.same_border:
        if len(set(group)) < 2:
            raise ValueError("--same-border needs at least two distinct cell numbers")
        ids.extend(group)
    cells, valid = prepare_cells(atlas, args.size, ids, palette, args.colkey)
    for first, *others in args.same_border:
        for i in others:
            diff = ImageChops.difference(cells[first], cells[i])
            # Only the one-pixel ring is shared; the interior is allowed to vary.
            diff.paste((0, 0, 0, 0), (1, 1, 7, 7))
            box = diff.getbbox(alpha_only=False)
            if box:
                print(f"Border differs between cells {first} and {i} inside pixel bounds {box}.")
                valid = False
    patch = tile_patch(cells, layout)
    panels = [patch]
    if args.reference:
        with Image.open(args.reference) as src:
            ref = src.convert("RGBA")
        if patch.size != ref.size:
            raise ValueError("reference must match the assembled patch at native size")
        # Hidden RGB in a transparent PNG has no effect on a Pyxel blit.
        ref.paste((0, 0, 0, 0), mask=ref.getchannel("A").point(lambda a: 255 if a == 0 else 0))
        difference = ImageChops.difference(patch, ref)
        # RGBA.getbbox() normally considers alpha alone, missing ink and seam changes.
        box = difference.getbbox(alpha_only=False)
        if box:
            x, y = box[:2]
            print(f"Reference differs inside pixel bounds {box}. Inspect the terrain around "
                  f"tile columns {x // 8}..{(box[2] - 1) // 8}, rows {y // 8}..{(box[3] - 1) // 8}.")
            valid = False
        # Show the layout, the reference and the differing pixels side by side.
        mask = Image.new("L", patch.size)
        for band in difference.split():
            mask = ImageChops.lighter(mask, band)
        marks = Image.new("RGBA", patch.size, (*INK, 255))
        marks.paste((245, 123, 139, 255), mask=mask.point(lambda v: 255 if v else 0))
        panels += [ref, marks]
    gap = 4 if len(panels) > 1 else 0
    w, h = patch.width * args.zoom, patch.height * args.zoom
    page = Image.new("RGBA", (len(panels) * w + gap * (len(panels) - 1), h))
    for n, panel in enumerate(panels):
        page.paste(panel.resize((w, h), Image.Resampling.NEAREST), (n * (w + gap), 0))
    return page, valid, len(cells)


def review_sprites(args, atlas, palette):
    w, h = args.size
    ids = args.frames or list(range((atlas.width // w) * (atlas.height // h)))
    cells, valid = prepare_cells(atlas, args.size, ids, palette, args.colkey, args.outer_ink)
    background = None
    if args.background:
        with Image.open(args.background) as src:
            bg = src.convert("RGBA")
        if bg.size != (w, h) or bg.getchannel("A").getextrema() != (255, 255):
            raise ValueError("background must be opaque and the size of one cell")
        background = bg.convert("RGB")
    origins = []
    if args.origins is not None:
        if len(args.origins) != len(ids) * 2:
            raise ValueError("--origins needs one integer X Y pair per sampled frame")
        origins = list(zip(args.origins[::2], args.origins[1::2]))
    return sprite_sheet(cells, ids, args.zoom, args.loop, background, origins), valid, len(cells)


def read_screen(path):
    frame = read_png(path).convert("RGBA")
    if frame.getchannel("A").getextrema() != (255, 255):
        raise ValueError(f"{path.name}: use an opaque game frame")
    return frame.convert("RGB")


def review_scene(args):
    paths = [args.source, *args.compare]
    palette = set(read_palette(args.palette))
    base = read_screen(args.source)
    width, height = base.size
    allowed = Image.new("L", base.size, 0 if args.allow_change else 255)
    for x, y, w, h in args.allow_change:
        if min(x, y) < 0 or min(w, h) < 1 or x + w > width or y + h > height:
            raise ValueError("--allow-change rectangles must fit the native frame")
        allowed.paste(255, (x, y, x + w, y + h))

    size = (width * args.zoom, height * args.zoom)
    pitch = max(100, size[0]) + 8
    row = size[1] + 22
    page = Image.new("RGB", (2 * pitch, row * len(paths)), PAPER)
    pen = ImageDraw.Draw(page)
    valid = True
    for i, path in enumerate(paths):
        frame = read_screen(path) if i else base
        if frame.size != base.size:
            raise ValueError(f"{path.name}: expected the reference frame size {base.size}")
        if any(rgb not in palette for _, rgb in frame.getcolors(width * height)):
            print(f"{path.name}: visible colors outside palette")
            valid = False
        y = i * row
        pen.text((4, y), f"Frame {i}", fill=INK)
        page.paste(frame.resize(size, Image.Resampling.NEAREST), (4, y + 16))
        if i:
            r, g, b = ImageChops.difference(base, frame).split()
            diff = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v else 0)
            outside = ImageChops.subtract(diff, allowed)
            bounds = outside.getbbox()
            print(f"{path.name}: {diff.histogram()[255]} changed pixels from frame 0")
            if bounds:
                print(f"Outside allowed regions: {outside.histogram()[255]} pixels in bounds {bounds}")
                valid = False
            overlay = Image.new("RGB", base.size, INK)
            overlay.paste((96, 216, 166), mask=diff)
            overlay.paste((245, 123, 139), mask=outside)
            overlay = overlay.resize(size, Image.Resampling.NEAREST)
            if args.zoom > 1:
                # Outline allowed regions on the scaled overlay so no native pixel is hidden.
                marker = ImageDraw.Draw(overlay)
                z = args.zoom
                for ax, ay, aw, ah in args.allow_change:
                    marker.rectangle((ax * z - 1, ay * z - 1, (ax + aw) * z, (ay + ah) * z),
                                     outline=(128, 128, 128))
            pen.text((pitch + 4, y), "From frame 0", fill=INK)
            page.paste(overlay, (pitch + 4, y + 16))
    return page, valid, f"{len(paths)} frames"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("sprites", "tiles", "scene"):
        p = modes.add_parser(mode)
        p.add_argument("source", type=Path, help="native-resolution reference PNG")
        p.add_argument("--output", type=Path, required=True, help="review PNG")
        p.add_argument("--palette", type=Path, help="project .pyxpal, one RRGGBB per line")
        p.add_argument("--zoom", type=int, default=4 if mode == "sprites" else 1)
        if mode == "scene":
            p.add_argument("--compare", type=Path, nargs="+", required=True, help="opaque frames at the same size")
            p.add_argument("--allow-change", type=int, nargs=4, action="append", default=[],
                           metavar=("X", "Y", "W", "H"), help="region allowed to differ (repeatable)")
            continue
        p.add_argument("--colkey", type=int, help="palette index drawn transparently")
        if mode == "sprites":
            p.add_argument("--size", type=int, nargs=2, required=True, metavar=("W", "H"))
            p.add_argument("--background", type=Path, help="opaque game PNG crop the size of one cell")
            p.add_argument("--outer-ink", type=int, metavar="INDEX",
                           help="check a closed, single-color exterior outline against this palette index")
            p.add_argument("--frames", nargs="+", type=int, help="cell indices in playback order")
            p.add_argument("--origins", nargs="+", type=int, metavar="PX",
                           help="drawn world origins in pixels: X Y per sampled frame")
            p.add_argument("--loop", action="store_true", help="compare first frame with last")
        else:
            p.set_defaults(size=(8, 8))
            p.add_argument("--same-border", nargs="+", type=int, action="append", default=[],
                           metavar="CELL", help="variants intended to share their outer ring (repeatable)")
            p.add_argument("--reference", type=Path, help="intended native-resolution patch PNG")
            p.add_argument("--layout", type=Path, required=True, help="rows of cell indices")
    args = parser.parse_args()
    try:
        if args.zoom < 1:
            raise ValueError("zoom must be a positive integer")
        if args.output.suffix.lower() != ".png":
            raise ValueError("output must be a PNG")
        inputs = (args.source, args.palette, getattr(args, "layout", None),
                  getattr(args, "background", None), getattr(args, "reference", None),
                  *getattr(args, "compare", []))
        if any(path and path.resolve() == args.output.resolve() for path in inputs):
            raise ValueError("choose an output separate from the source files")
        if args.mode == "scene":
            page, valid, summary = review_scene(args)
        else:
            review = review_tiles if args.mode == "tiles" else review_sprites
            page, valid, count = review(args, *read_atlas(args))
            summary = f"{count} distinct cells"
        page.save(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Reviewed {summary}. Wrote {args.output}")
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
