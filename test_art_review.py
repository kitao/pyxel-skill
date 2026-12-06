"""Check the installed skill's review commands on native pixels."""

import subprocess
import sys
from pathlib import Path

from PIL import Image

SCRIPT = Path(__file__).resolve().parent / "scripts" / "review_art.py"


def run_review(mode, source, output, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), mode, str(source), "--output", str(output), *map(str, args)],
        capture_output=True, text=True,
    )


def test_local_scene_repaint_keeps_fixed_pixels_and_checks_every_frame(tmp_path):
    base = tmp_path / "canal.png"
    ripple = tmp_path / "ripple.png"
    drift = tmp_path / "drift.png"
    palette = tmp_path / "canal.pyxpal"
    output = tmp_path / "review.png"
    palette.write_text("000000\n000001\nffffff\n")
    scene = Image.new("RGB", (16, 8))
    scene.save(base)
    scene.putpixel((4, 3), (255, 255, 255))
    scene.putpixel((15, 6), (0, 0, 1))
    scene.save(ripple)
    args = ["--palette", palette, "--allow-change", 3, 2, 2, 2, "--allow-change", 15, 6, 1, 1]
    passed = run_review("scene", base, output, "--compare", ripple, *args)
    assert passed.returncode == 0 and "2 changed pixels" in passed.stdout
    scene.putpixel((5, 3), (0, 0, 1))
    scene.save(drift)
    result = run_review("scene", base, output, "--compare", ripple, drift, *args)
    assert result.returncode == 1 and "1 pixels in bounds (5, 3, 6, 4)" in result.stdout
    with Image.open(output) as review:
        assert (245, 123, 139) in {color for _, color in review.getcolors(review.width * review.height)}
    # At zoom 2 or more the allowed regions are outlined without covering native pixels.
    run_review("scene", base, output, "--compare", ripple, *args, "--zoom", 2)
    with Image.open(output) as review:
        assert (128, 128, 128) in {color for _, color in review.getcolors(review.width * review.height)}
    assert run_review("scene", base, drift, "--compare", ripple, drift).returncode == 2
    assert run_review("scene", base, output, "--compare", ripple, "--allow-change", 16, 6, 1, 1).returncode == 2


def test_sprite_loop_with_game_background_and_palette_key(tmp_path):
    source = tmp_path / "actor.png"
    output = tmp_path / "walk.png"
    bg = tmp_path / "ground.png"
    Image.new("RGB", (3, 1), "#395c98").save(bg)
    # The red ink moves one pixel and changes shade. Opaque black is the game's key.
    atlas = Image.new("RGB", (6, 1))
    atlas.putdata([
        (212, 24, 108), (212, 24, 108), (0, 0, 0),
        (0, 0, 0), (255, 151, 152), (212, 24, 108),
    ])
    atlas.save(source)
    r = run_review("sprites", source, output, "--size", 3, 1, "--frames", 1, 0, 1,
                   "--colkey", 0, "--loop", "--background", bg)
    assert r.returncode == 0, r.stderr
    with Image.open(output) as sheet:
        colors = {color for _, color in sheet.getcolors(sheet.width * sheet.height)}
        assert {(57, 92, 152), (96, 216, 166), (245, 123, 139), (243, 200, 91)} <= colors


def test_handbell_closed_ink_survives_each_pose_and_detects_a_gap(tmp_path):
    from scripts.review_art import DEFAULT_COLORS

    rows = (SCRIPT.parents[1] / "examples" / "handbell.txt").read_text().splitlines()
    atlas = Image.new("P", (64, 16))
    atlas.putpalette(bytes.fromhex("".join(DEFAULT_COLORS)))
    atlas.putdata([int(pixel, 16) for row in rows for pixel in "".join(row.split())])
    source, output = tmp_path / "bell.png", tmp_path / "review.png"
    args = ["--size", 16, 16, "--colkey", 2, "--outer-ink", 0]
    atlas.save(source)
    assert run_review("sprites", source, output, *args).returncode == 0
    # Expose the right cheek in the idle pose by clearing an outline pixel.
    atlas.putpixel((9, 6), 2)
    atlas.save(source)
    result = run_review("sprites", source, output, *args)
    assert result.returncode == 1 and "cell 0:" in result.stdout
    assert "(8, 6)" in result.stdout and "cell 1:" not in result.stdout


def test_closed_ink_leaves_enclosed_holes_to_the_artist(tmp_path):
    source, output = tmp_path / "ring.png", tmp_path / "review.png"
    ring = Image.new("RGBA", (5, 5), "black")
    ring.paste("#e9c35b", (1, 1, 4, 4))
    ring.putpixel((2, 2), (0, 0, 0, 0))
    ring.save(source)
    assert run_review("sprites", source, output, "--size", 5, 5, "--outer-ink", 0).returncode == 0


def test_native_rows_show_black_ink_on_light_and_dark_grounds(tmp_path):
    from scripts.review_art import INK, PAPER

    source, output = tmp_path / "ring.png", tmp_path / "review.png"
    ring = Image.new("RGBA", (5, 5), (0, 0, 0, 0))
    ring.paste("black", (0, 0, 5, 5))
    ring.paste((0, 0, 0, 0), (1, 1, 4, 4))
    ring.save(source)
    assert run_review("sprites", source, output, "--size", 5, 5).returncode == 0
    with Image.open(output) as sheet:
        sheet = sheet.convert("RGB")
        found = set()
        for ground in (PAPER, INK):
            expected = Image.new("RGB", ring.size, ground)
            expected.paste(ring, mask=ring.getchannel("A"))
            for y in range(sheet.height - 4):
                for x in range(sheet.width - 4):
                    if sheet.crop((x, y, x + 5, y + 5)).tobytes() == expected.tobytes():
                        found.add(ground)
        # A black outline is legible at 1x only on the light row.
        assert found == {PAPER, INK}


def test_outline_uses_project_indices_even_when_colors_look_identical(tmp_path):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    palette = tmp_path / "actor.pyxpal"
    # Three equal RGBs with distinct jobs: outline, costume, and empty space.
    palette.write_text("000000\n000000\n000000\n")
    actor = Image.new("P", (3, 3), 0)
    actor.putpalette([0] * 9)
    actor.putpixel((1, 1), 1)
    actor.putpixel((0, 0), 2)
    actor.save(source, transparency=2)
    args = ["--size", 3, 3, "--palette", palette, "--outer-ink", 0]
    for key in ([], ["--colkey", 2]):
        assert run_review("sprites", source, output, *args, *key).returncode == 0
    assert run_review("sprites", source, output, *args, "--colkey", 0).returncode == 2
    actor.putpixel((2, 1), 1)
    actor.save(source, transparency=2)
    result = run_review("sprites", source, output, *args, "--colkey", 2)
    assert result.returncode == 1 and "(2, 1)" in result.stdout
    actor.convert("RGB").save(source)
    assert run_review("sprites", source, output, *args).returncode == 2


def test_declared_colkey_does_not_silently_erase_opaque_ink(tmp_path):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    atlas = Image.new("RGBA", (4, 1), (0, 0, 0, 0))
    atlas.putpixel((2, 0), (0, 0, 0, 255))
    atlas.putpixel((3, 0), (233, 195, 91, 255))
    atlas.save(source)
    # The selected cell is opaque, while the sheet declares transparency elsewhere.
    args = ["--size", 2, 1, "--frames", 1]
    assert run_review("sprites", source, output, *args, "--colkey", 2).returncode == 0
    result = run_review("sprites", source, output, *args, "--colkey", 0)
    assert result.returncode == 1 and "opaque source pixels would disappear" in result.stdout


def test_import_review_reports_bad_source_cell_but_keeps_evidence(tmp_path):
    source = tmp_path / "item.png"
    output = tmp_path / "review.png"
    atlas = Image.new("RGBA", (4, 1))
    atlas.putdata([(2, 3, 4, 0), (238, 238, 238, 255),
                   (255, 0, 0, 100), (255, 0, 0, 255)])
    atlas.save(source)
    r = run_review("sprites", source, output, "--size", 2, 1)
    assert r.returncode == 1
    assert "cell 1: 1 partially transparent pixels, 1 visible colors outside palette" in r.stdout
    assert "cell 0:" not in r.stdout
    assert output.exists()
    # Importing only the first cell ignores unused art and hidden RGB.
    r = run_review("sprites", source, output, "--size", 2, 1, "--frames", 0)
    assert r.returncode == 0


def test_tile_patch_uses_row_major_ids_and_custom_palette(tmp_path):
    source = tmp_path / "tiles.png"
    output = tmp_path / "patch.png"
    layout = tmp_path / "patch.txt"
    palette = tmp_path / "game.pyxpal"
    palette.write_text("000000\nff0000\n00ff00\n0000ff\n")
    colors = ["#000000", "#ff0000", "#00ff00", "#0000ff"]
    atlas = Image.new("RGB", (16, 16))
    for i, color in enumerate(colors):
        x, y = (i % 2) * 8, (i // 2) * 8
        atlas.paste(color, (x, y, x + 8, y + 8))
    atlas.save(source)
    layout.write_text("3 0 2\n1 3 1\n")
    r = run_review("tiles", source, output, "--palette", palette, "--layout", layout)
    assert r.returncode == 0, r.stderr
    with Image.open(output) as patch:
        assert patch.size == (24, 16)
        for y, row in enumerate([[3, 0, 2], [1, 3, 1]]):
            for x, i in enumerate(row):
                tile = patch.crop((8 * x, 8 * y, 8 * x + 8, 8 * y + 8))
                assert tile.getcolors() == [(64, (*bytes.fromhex(colors[i][1:]), 255))]
    for invalid in ("1 2\n3\n", "4\n"):
        layout.write_text(invalid)
        assert run_review("tiles", source, output, "--layout", layout).returncode == 2


def test_reference_catches_color_only_error_in_opaque_corner(tmp_path):
    source = tmp_path / "tiles.png"
    ref = tmp_path / "intended.png"
    layout = tmp_path / "bend.txt"
    output = tmp_path / "review.png"
    layout.write_text("0 0\n0 0\n")
    Image.new("RGB", (8, 8), "#395c98").save(source)
    patch = Image.new("RGBA", (16, 16), "#395c98")
    patch.save(ref)
    args = ["--layout", layout, "--reference", ref, "--zoom", 3]
    assert run_review("tiles", source, output, *args).returncode == 0
    patch.putpixel((8, 7), (238, 238, 238, 255))
    patch.save(ref)
    result = run_review("tiles", source, output, *args)
    assert result.returncode == 1
    assert "tile columns 1..1, rows 0..0" in result.stdout
    # Layout, reference and difference panels sit side by side at the same zoom.
    with Image.open(output) as review:
        assert review.size == (3 * 48 + 2 * 4, 48)
        marks = review.convert("RGB").crop((2 * (48 + 4), 0, 3 * 48 + 8, 48))
        assert marks.getpixel((8 * 3, 7 * 3)) == (245, 123, 139)
        assert marks.getpixel((0, 0)) == (36, 36, 36)


def test_indexed_tile_preserves_black_ink_with_identical_key_rgb(tmp_path):
    source = tmp_path / "tiles.png"
    output = tmp_path / "patch.png"
    layout = tmp_path / "layout.txt"
    palette = tmp_path / "game.pyxpal"
    palette.write_text("000000\n000000\n")
    tile = Image.new("P", (8, 8), 1)
    tile.putpalette([0, 0, 0, 0, 0, 0])
    tile.putpixel((4, 4), 0)
    tile.save(source)
    layout.write_text("0\n")
    args = ["--layout", layout, "--palette", palette, "--colkey", 1]
    assert run_review("tiles", source, output, *args).returncode == 0
    with Image.open(output) as patch:
        assert patch.getpixel((4, 4)) == (0, 0, 0, 255)
        assert patch.getpixel((0, 0)) == (0, 0, 0, 0)
    tile.convert("RGB").save(source)
    assert run_review("tiles", source, output, *args).returncode == 2


def test_world_row_compares_placed_feet_in_current_cell(tmp_path):
    from scripts.review_art import world_changes

    old = Image.new("RGBA", (5, 4))
    old.putpixel((3, 2), (238, 238, 238, 255))
    new = Image.new("RGBA", old.size)
    new.putpixel((1, 3), (238, 238, 238, 255))
    # Actor moved right two and up one; its boot stayed on the same paving stone.
    origin = (-4, 22)
    planted = world_changes(old, new, (-6, 23), origin)
    assert planted.getpixel((1, 3)) == (176, 176, 176)
    slipped = world_changes(old, new, (-7, 23), origin)
    assert slipped.getpixel((1, 3)) == (96, 216, 166)
    assert slipped.getpixel((0, 3)) == (245, 123, 139)

    source = tmp_path / "step.png"
    atlas = Image.new("RGBA", (10, 4))
    atlas.paste(old)
    atlas.paste(new, (5, 0))
    atlas.save(source)
    out = tmp_path / "review.png"
    r = run_review("sprites", source, out, "--size", 5, 4, "--origins", -6, 23, -4, 22)
    assert r.returncode == 0, r.stderr
    with Image.open(out) as sheet:
        assert (176, 176, 176) in {color for _, color in sheet.getcolors(sheet.width * sheet.height)}
    assert run_review("sprites", source, out, "--size", 5, 4, "--origins", 0, 0).returncode == 2


def test_interchangeable_tiles_can_vary_inside_but_must_match_at_edge(tmp_path):
    source = tmp_path / "variants.png"
    layout = tmp_path / "one.txt"
    layout.write_text("0 0\n")
    output = tmp_path / "patch.png"
    atlas = Image.new("RGB", (24, 8), "#395c98")
    atlas.putpixel((9, 1), (238, 238, 238))
    atlas.save(source)
    args = ["--layout", layout, "--same-border", 0, 1, "--same-border", 1, 2]
    assert run_review("tiles", source, output, *args).returncode == 0
    # A key-colored hole in a variant absent from the layout still changes the join.
    atlas.putpixel((23, 2), (0, 0, 0))
    atlas.save(source)
    result = run_review("tiles", source, output, *args, "--colkey", 0)
    assert result.returncode == 1
    assert "Border differs between cells 1 and 2 inside pixel bounds (7, 2, 8, 3)" in result.stdout
    assert "between cells 0 and 1" not in result.stdout
    assert output.is_file()
