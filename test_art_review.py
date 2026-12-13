"""Check the installed skill's review commands on native pixels."""

import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parent / "scripts" / "review_art.py"


def run_review(mode, source, output, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), mode, str(source), "--output", str(output), *map(str, args)],
        capture_output=True, text=True,
    )


@pytest.mark.parametrize("alias", ["hardlink", "case"])
def test_output_alias_preserves_source_bytes(tmp_path, alias):
    source = tmp_path / "actor.png"
    Image.new("RGB", (8, 8)).save(source)
    original = source.read_bytes()
    if alias == "hardlink":
        output = tmp_path / "linked.png"
        output.hardlink_to(source)
    else:
        output = tmp_path / "ACTOR.PNG"
        if not output.exists():
            result = run_review("sprites", source, output, "--size", 8, 8)
            assert result.returncode == 0 and output.is_file()
            assert source.read_bytes() == original
            return
    result = run_review("sprites", source, output, "--size", 8, 8)
    assert source.read_bytes() == original
    assert result.returncode == 2 and "output separate" in result.stderr


def test_failed_save_preserves_previous_review(tmp_path, monkeypatch):
    from scripts import review_art

    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    Image.new("RGB", (8, 8)).save(source)
    Image.new("RGB", (3, 3)).save(output)
    original, previous = source.read_bytes(), output.read_bytes()

    def incomplete_save(self, path):
        Path(path).write_bytes(b"partial PNG")
        raise OSError("disk full")

    monkeypatch.setattr(Image.Image, "save", incomplete_save)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "sprites", str(source), "--size", "8", "8",
                                      "--output", str(output)])
    with pytest.raises(SystemExit) as error:
        review_art.main()
    assert error.value.code == 2
    assert source.read_bytes() == original and output.read_bytes() == previous
    assert set(tmp_path.iterdir()) == {source, output}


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
    assert "first at (0, 0)" in result.stdout


@pytest.mark.parametrize("mode", ["P", "RGB"])
def test_unused_png_transparency_still_protects_visible_ink(tmp_path, mode):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    atlas = Image.new("P", (2, 1))
    atlas.putpalette(bytes.fromhex("000000 2b335f 7e2072"))
    atlas.putdata([1, 2])
    if mode == "P":
        atlas.save(source, transparency=0)
    else:
        atlas.convert("RGB").save(source, transparency=(0, 0, 0))

    result = run_review("sprites", source, output, "--size", 2, 1, "--colkey", 2)
    assert result.returncode == 1 and "1 opaque source pixels would disappear" in result.stdout
    assert output.is_file()
    assert run_review("sprites", source, output, "--size", 2, 1, "--colkey", 0).returncode == 0


@pytest.mark.parametrize("unused_alpha, expected_status", [(255, 0), (128, 1)])
def test_indexed_alpha_table_with_unused_entry(tmp_path, unused_alpha, expected_status):
    source, output = tmp_path / "tile.png", tmp_path / "review.png"
    layout = tmp_path / "layout.txt"
    layout.write_text("0\n")
    tile = Image.new("P", (8, 8), 2)
    tile.putpalette(bytes([0, 0, 0, unused_alpha]) + bytes.fromhex("2b335fff 7e2072ff"), "RGBA")
    tile.putpixel((4, 4), 1)
    tile.save(source)
    result = run_review("tiles", source, output, "--layout", layout, "--colkey", 2)
    assert result.returncode == expected_status, result.stdout + result.stderr
    with Image.open(output) as patch:
        assert patch.getpixel((0, 0)) == (0, 0, 0, 0)
        assert patch.getpixel((4, 4)) == (43, 51, 95, 255)


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


@pytest.mark.parametrize("position", [b"IDAT", b"IEND"])
@pytest.mark.parametrize("has_mask", [False, True])
def test_transparency_text_and_palette_alpha(tmp_path, position, has_mask):
    source, output = tmp_path / "tile.png", tmp_path / "review.png"
    tile = Image.new("P", (8, 8), 2)
    tile.putpalette(bytes.fromhex("000000 2b335f 7e2072"))
    tile.paste(0, (0, 0, 2, 8))
    tile.paste(1, (2, 0, 4, 8))
    tile.save(source, transparency=bytes([0, 255, 10]) if has_mask else None)
    png = source.read_bytes()
    offset = png.index(position) - 4
    source.write_bytes(png[:offset] + png_chunk(b"tEXt", b"transparency\0artist note") + png[offset:])
    layout = tmp_path / "layout.txt"
    layout.write_text("0\n")
    result = run_review("tiles", source, output, "--layout", layout, "--colkey", 0)
    assert result.returncode == int(has_mask), result.stdout + result.stderr
    if has_mask:
        assert "32 partially transparent pixels" in result.stdout
    with Image.open(output) as review:
        assert review.getpixel((0, 0)) == (0, 0, 0, 0)
        assert review.getpixel((2, 0)) == (43, 51, 95, 255)
        assert review.getpixel((4, 0)) == (126, 32, 114, 10 if has_mask else 255)


def write_png_tile(path, depth, color_type, row, key=None):
    # Pillow's writer cannot generate every PNG sample depth and color type.
    header = struct.pack(">IIBBBBB", 8, 8, depth, color_type, 0, 0, 0)
    transparency = png_chunk(b"tRNS", struct.pack(">" + "H" * len(key), *key)) if key else b""
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", header) + transparency
                     + png_chunk(b"IDAT", zlib.compress((b"\0" + row) * 8)) + png_chunk(b"IEND", b""))


@pytest.mark.parametrize("depth, color_type, row, key, visible", [
    (2, 0, b"\x66" * 2, (1,), 170),
    (4, 0, b"\x5a" * 4, (5,), 170),
    (16, 0, bytes.fromhex("5555 aaaa") * 4, (0x5555,), 170),
    (16, 2, bytes.fromhex("5500 5500 5500 ab00 ab00 ab00") * 4, (0x5500,) * 3, 170),
    (16, 2, bytes.fromhex("5555 5555 5555 5555 5555 5556") * 4, (0x5555,) * 3, 85),
], ids=["gray2", "gray4", "gray16", "rgb16-rounded", "rgb16-same-visible-rgb"])
def test_png_transparent_color_matches_original_samples(tmp_path, depth, color_type, row, key, visible):
    source, output = tmp_path / "tile.png", tmp_path / "review.png"
    write_png_tile(source, depth, color_type, row, key)
    palette, layout = tmp_path / "game.pyxpal", tmp_path / "layout.txt"
    palette.write_text("000000\n555555\naaaaaa\n")
    layout.write_text("0\n")
    args = ["--palette", palette, "--layout", layout]
    assert run_review("tiles", source, output, *args, "--reference", source).returncode == 0
    with Image.open(output) as patch:
        assert patch.getpixel((0, 0)) == (0, 0, 0, 0)
        assert patch.getpixel((1, 0)) == (visible, visible, visible, 255)
    result = run_review("tiles", source, output, *args, "--colkey", 1)
    if visible == 85:
        assert result.returncode == 1 and "32 opaque source pixels" in result.stdout
    else:
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("color_type, pixel, expected", [
    (0, bytes.fromhex("00ff"), "010101"),
    (2, bytes.fromhex("00ff 0123 0201"), "010102"),
])
def test_16bit_alpha_preserves_opaque_reference_and_partial_pixels(tmp_path, color_type, pixel, expected):
    source, ref, output = tmp_path / "tile.png", tmp_path / "ref.png", tmp_path / "review.png"
    write_png_tile(source, 16, color_type, pixel * 8)
    write_png_tile(ref, 16, color_type + 4, (pixel + b"\xff\xff") * 8)
    palette, layout = tmp_path / "game.pyxpal", tmp_path / "layout.txt"
    palette.write_text(expected + "\n")
    layout.write_text("0\n")
    result = run_review("tiles", source, output, "--reference", ref, "--layout", layout, "--palette", palette)
    assert result.returncode == 0, result.stdout + result.stderr

    row = b"".join(pixel + struct.pack(">H", alpha) for alpha in (0, 1, 65534, 65535))
    write_png_tile(ref, 16, color_type + 4, row * 2)
    result = run_review("tiles", ref, output, "--layout", layout, "--palette", palette)
    assert result.returncode == 1 and "32 partially transparent pixels" in result.stdout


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
    assert "first partially transparent pixel at (0, 0)" in r.stdout
    assert "first outside color #ff0000 at (0, 0)" in r.stdout
    assert r.stdout.splitlines()[-1].startswith("Issues found.")
    assert "cell 0:" not in r.stdout
    assert output.exists()
    # Importing only the first cell ignores unused art and hidden RGB.
    r = run_review("sprites", source, output, "--size", 2, 1, "--frames", 0)
    assert r.returncode == 0
    assert r.stdout.splitlines()[-1].startswith("Checks passed.")


@pytest.mark.parametrize("separator", [" ", "\v", "\r"])
def test_palette_requires_one_color_per_line(tmp_path, separator):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    palette = tmp_path / "game.pyxpal"
    Image.new("RGB", (1, 1), "#2b335f").save(source)
    args = ["--size", 1, 1, "--palette", palette]
    palette.write_bytes(f"000000\r\n\r\n2b335f{separator}7e2072\r\n".encode())
    result = run_review("sprites", source, output, *args)
    assert result.returncode == 2 and "line 3" in result.stderr
    assert not output.exists()

    palette.write_bytes("000000\r\n\r\n\t2B335F\u00a0\r\n7e2072\r\n".encode())
    assert run_review("sprites", source, output, *args).returncode == 0


@pytest.mark.parametrize("separator", ["\x1c", "\x1d", "\x1e", "\x1f"])
def test_palette_rejects_control_separators_at_line_edges(tmp_path, separator):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    palette = tmp_path / "game.pyxpal"
    palette.write_text(f"000000\n{separator}2b335f{separator}\n")
    Image.new("RGB", (1, 1), "#2b335f").save(source)
    result = run_review("sprites", source, output, "--size", 1, 1, "--palette", palette)
    assert result.returncode == 2 and "line 2" in result.stderr
    assert not output.exists()


def test_palette_stops_at_last_drawable_index(tmp_path):
    source, output = tmp_path / "actor.png", tmp_path / "review.png"
    palette = tmp_path / "game.pyxpal"
    colors = "".join(f"{index:06x}\n" for index in range(256))
    palette.write_text(colors)
    Image.new("RGB", (1, 1), "#0000ff").save(source)
    args = ["--size", 1, 1, "--palette", palette]
    assert run_review("sprites", source, output, *args, "--colkey", 255).returncode == 0
    original = output.read_bytes()

    palette.write_text(colors + "\n000100\n")
    result = run_review("sprites", source, output, *args)
    assert result.returncode == 2 and "256" in result.stderr and "line 258" in result.stderr
    assert output.read_bytes() == original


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


def test_bell_study_isolates_line_weight_from_material(tmp_path):
    from scripts.review_art import prepare_cells, read_palette

    path = SCRIPT.parents[1] / "assets" / "bell-cells.png"
    with Image.open(path) as source:
        cells, valid, views = prepare_cells(source.convert("RGBA"), (20, 20), [0, 1, 2],
                                            read_palette(None), 2, False, outer_ink=0)
    assert valid  # All three have a closed exterior.
    assert views[0].getpixel((6, 8)) == (243, 200, 91)
    assert (243, 200, 91) not in {rgb for _, rgb in views[1].getcolors()}
    assert views[1].tobytes() == views[2].tobytes()
    assert cells[1].tobytes() != cells[2].tobytes()
    # Keep the native-size teaching strip consistent with the actual atlas.
    with Image.open(SCRIPT.parents[1] / "assets" / "bell-study.png") as study:
        for i, cell in cells.items():
            x = 72 + i * 144
            rendered = Image.new("RGB", cell.size, "#395c98")
            rendered.paste(cell, mask=cell.getchannel("A"))
            assert study.convert("RGB").crop((x-10, 5, x+10, 25)).tobytes() == rendered.tobytes()
    output = tmp_path / "review.png"
    result = run_review("sprites", path, output, "--size", 20, 20, "--colkey", 2,
                        "--outer-ink", 0, "--frames", 0, 1, 2, 0)
    assert result.returncode == 0
    assert result.stdout.count("Inspect line weight") == 1
    assert "cell 0 at (6, 8)" in result.stdout
    assert "Review line weight" in result.stdout


def test_outline_marks_thick_strokes_exposed_on_both_sides_and_keeps_eyes(capsys):
    from scripts.review_art import inspect_outer_ink

    shape = Image.new("RGBA", (9, 9), "black")
    shape.paste("#e9c35b", (1, 1, 8, 8))
    shape.putpixel((4, 4), (0, 0, 0, 255))  # Isolated eye
    _, valid = inspect_outer_ink(0, shape, shape, (0, 0, 0))
    assert valid and "line weight" not in capsys.readouterr().out
    shape.paste("black", (1, 1, 8, 2))
    view, valid = inspect_outer_ink(0, shape, shape, (0, 0, 0))
    assert valid and view.getpixel((4, 1)) == (243, 200, 91)
    solid = Image.new("RGBA", (2, 4), "black")
    view, valid = inspect_outer_ink(1, solid, solid, (0, 0, 0))
    assert valid and view.getpixel((1, 2)) == (243, 200, 91)
    shape.putpixel((4, 0), (233, 195, 91, 255))
    view, valid = inspect_outer_ink(2, shape, shape, (0, 0, 0))
    assert not valid and view.getpixel((4, 0)) == (245, 123, 139)


@pytest.mark.parametrize("transpose", [False, True])
@pytest.mark.parametrize("direction", [-1, 1])
def test_outline_steps_in_all_directions(transpose, direction):
    from scripts.review_art import uneven_steps

    def xy(x, y):
        return (direction * y, x) if transpose else (x, direction * y)

    def profile(lengths):
        return {xy(sum(lengths[:i]) + x, i) for i, length in enumerate(lengths)
                for x in range(length)}

    for lengths in ([2, 2, 2, 2, 2], [5, 4, 3, 2, 1], [2, 3, 2, 3]):
        assert not uneven_steps(profile(lengths))
    assert uneven_steps(profile([2, 2, 4, 2, 2])) == {xy(i, 2) for i in range(4, 8)}
    assert uneven_steps(profile([3, 3, 1, 3])) == {xy(6, 2)}
    bump = {xy(i, int(i == 3)) for i in range(7)}
    assert uneven_steps(bump) == {xy(3, 1)}
    assert not uneven_steps(bump - {xy(4, 0)})
