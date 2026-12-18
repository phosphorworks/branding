#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: CC-BY-SA-4.0
"""Verify Phosphor cursor definitions, SVG sources and XCursor binary themes.

Usage:

    python3 scripts/test_cursors.py               # build into a temp dir and verify
    python3 scripts/test_cursors.py <themes_dir>  # verify already-built themes in <themes_dir>

Standard library only. Uses libXcursor via ctypes for an extra parser check when available.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
from pathlib import Path
import struct
import sys
import tempfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import cursors  # noqa: E402


def _check(condition: bool, message: str) -> None:
    """Enforce a test condition even when Python runs with -O."""
    if not condition:
        raise AssertionError(message)


def verify_spec() -> None:
    _check(len(cursors.SHAPES) == 35, f"Expected 35 shapes, got {len(cursors.SHAPES)}")

    wp_ids = [s.wp_id for s in cursors.SHAPES]
    _check(sorted(wp_ids) == list(range(1, 36)), f"wp_ids must cover 1..35, got {sorted(wp_ids)}")

    names = [s.name for s in cursors.SHAPES]
    _check(len(set(names)) == 35, "Duplicate canonical cursor names")
    canonical_set = set(names)

    all_aliases: list[str] = []
    non_self_aliases: dict[str, str] = {}
    for spec in cursors.SHAPES:
        _check(0 <= spec.hx < cursors.GRID_SIZE, f"{spec.name}: hx={spec.hx} out of bounds")
        _check(0 <= spec.hy < cursors.GRID_SIZE, f"{spec.name}: hy={spec.hy} out of bounds")
        for alias in spec.aliases:
            _check(alias not in all_aliases, f"Duplicate alias {alias!r}")
            all_aliases.append(alias)
            if alias != spec.name:
                _check(alias not in canonical_set, f"Alias {alias!r} collides with canonical shape")
                non_self_aliases[alias] = spec.name

    _check(len(all_aliases) == 58, f"Expected 58 unique aliases, got {len(all_aliases)}")
    _check(len(non_self_aliases) == 52, f"Expected 52 non-self aliases, got {len(non_self_aliases)}")

    animated_names = sorted(s.name for s in cursors.SHAPES if s.animated)
    _check(animated_names == ["progress", "wait"], f"Unexpected animated shapes: {animated_names}")
    for spec in cursors.SHAPES:
        if spec.animated:
            _check(spec.frame_count == 12, f"{spec.name}: expected 12 frames")
            _check(spec.frame_delay_ms == 60, f"{spec.name}: expected 60 ms delay")
        else:
            _check(spec.frame_count == 1, f"{spec.name}: expected 1 frame")
            _check(spec.frame_delay_ms == 0, f"{spec.name}: expected 0 ms delay")


def verify_scaled_hotspot() -> None:
    expected: dict[str, dict[int, tuple[int, int]]] = {
        "default": {24: (4, 3), 32: (5, 4), 48: (8, 6), 64: (11, 8)},
        "pointer": {24: (9, 3), 32: (12, 4), 48: (18, 6), 64: (24, 8)},
        "zoom-in": {24: (10, 10), 32: (13, 13), 48: (20, 20), 64: (27, 27)},
        "wait": {24: (12, 12), 32: (16, 16), 48: (24, 24), 64: (32, 32)},
    }
    for name, by_size in expected.items():
        spec = cursors.SHAPES_BY_NAME[name]
        for size, want in by_size.items():
            got = cursors.scaled_hotspot(spec, size)
            _check(got == want, f"scaled_hotspot({name}, {size}) = {got}, expected {want}")

    # Verify clamping near the upper boundary.
    edge_spec = cursors.CursorSpec(
        name="edge",
        wp_id=99,
        wp_name="edge",
        group="test",
        hx=24,
        hy=24,
        aliases=(),
    )
    for size in cursors.SIZES:
        got = cursors.scaled_hotspot(edge_spec, size)
        _check(got == (size - 1, size - 1), f"scaled_hotspot(edge, {size}) = {got}, expected clamped")


def verify_encoder_unit() -> None:
    # Straight RGBA: (255, 128, 64, 128), (10, 20, 30, 0), (200, 100, 50, 255), (255, 255, 255, 1)
    rgba = bytes([
        255, 128, 64, 128,
        10, 20, 30, 0,
        200, 100, 50, 255,
        255, 255, 255, 1,
    ])
    premul = cursors.rgba_to_xcursor_pixels(rgba)
    _check(len(premul) == 16, f"Unexpected premultiplied length: {len(premul)}")
    # Pixel 0: a=128 -> b=(64*128+127)//255=32, g=(128*128+127)//255=64, r=(255*128+127)//255=128
    _check(list(premul[0:4]) == [32, 64, 128, 128], f"Unexpected pixel 0: {list(premul[0:4])}")
    # Pixel 1: a=0 -> all zero
    _check(list(premul[4:8]) == [0, 0, 0, 0], f"Unexpected pixel 1: {list(premul[4:8])}")
    # Pixel 2: a=255 -> exact BGRA
    _check(list(premul[8:12]) == [50, 100, 200, 255], f"Unexpected pixel 2: {list(premul[8:12])}")
    # Pixel 3: a=1 -> premultiplied channels <= 1
    _check(list(premul[12:16]) == [1, 1, 1, 1], f"Unexpected pixel 3: {list(premul[12:16])}")

    img = cursors.XCursorImage(
        nominal_size=2,
        width=2,
        height=2,
        xhot=1,
        yhot=0,
        delay=60,
        pixels=premul,
    )
    encoded = cursors.encode_xcursor([img])
    decoded = cursors.decode_xcursor(encoded)
    _check(decoded == [img], "XCursor encode/decode round-trip mismatch")

    # Reject corrupted magic.
    try:
        cursors.decode_xcursor(b"XXXX" + encoded[4:])
    except ValueError:
        pass
    else:
        raise AssertionError("decode_xcursor accepted invalid magic")


def verify_libxcursor_if_available(themes_dir: Path) -> bool:
    lib_name = ctypes.util.find_library("Xcursor")
    if not lib_name:
        return False
    try:
        lib = ctypes.CDLL(lib_name)
    except OSError:
        return False

    class CXcursorImage(ctypes.Structure):
        _fields_ = [
            ("version", ctypes.c_uint32),
            ("size", ctypes.c_uint32),
            ("width", ctypes.c_uint32),
            ("height", ctypes.c_uint32),
            ("xhot", ctypes.c_uint32),
            ("yhot", ctypes.c_uint32),
            ("delay", ctypes.c_uint32),
            ("pixels", ctypes.POINTER(ctypes.c_uint32)),
        ]

    class CXcursorImages(ctypes.Structure):
        _fields_ = [
            ("nimage", ctypes.c_int),
            ("images", ctypes.POINTER(ctypes.POINTER(CXcursorImage))),
            ("name", ctypes.c_char_p),
        ]

    lib.XcursorFilenameLoadImages.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.XcursorFilenameLoadImages.restype = ctypes.POINTER(CXcursorImages)
    lib.XcursorImagesDestroy.argtypes = [ctypes.POINTER(CXcursorImages)]
    lib.XcursorImagesDestroy.restype = None

    sample_shapes = ("default", "progress", "wait", "zoom-in", "not-allowed")
    for theme_name in cursors.THEME_NAMES:
        for shape_name in sample_shapes:
            spec = cursors.SHAPES_BY_NAME[shape_name]
            path = themes_dir / theme_name / "cursors" / shape_name
            for size in cursors.SIZES:
                res = lib.XcursorFilenameLoadImages(os.fsencode(path), size)
                _check(bool(res), f"libXcursor failed to load {path} at size {size}")
                try:
                    expected_frames = 12 if spec.animated else 1
                    _check(
                        res.contents.nimage == expected_frames,
                        f"libXcursor {path}@{size}: got {res.contents.nimage} frames, expected {expected_frames}",
                    )
                    xhot, yhot = cursors.scaled_hotspot(spec, size)
                    for idx in range(expected_frames):
                        im = res.contents.images[idx].contents
                        _check(
                            im.width == size and im.height == size,
                            f"libXcursor {path}@{size}[{idx}]: size {im.width}x{im.height} != {size}x{size}",
                        )
                        _check(
                            im.xhot == xhot and im.yhot == yhot,
                            f"libXcursor {path}@{size}[{idx}]: hotspot ({im.xhot},{im.yhot}) != ({xhot},{yhot})",
                        )
                        _check(
                            im.delay == (60 if spec.animated else 0),
                            f"libXcursor {path}@{size}[{idx}]: unexpected delay {im.delay}",
                        )
                finally:
                    lib.XcursorImagesDestroy(res)
    return True


def verify_theme(theme_dir: Path, variant: str) -> None:
    palette = cursors.PALETTES[variant]
    index_path = theme_dir / "index.theme"
    _check(index_path.is_file(), f"Missing {index_path}")
    index_text = index_path.read_text(encoding="utf-8")
    _check("[Icon Theme]\n" in index_text, f"{index_path}: missing [Icon Theme] header")
    _check(f"Name={palette.theme_name}\n" in index_text, f"{index_path}: missing Name")
    _check("Inherits=hicolor\n" in index_text, f"{index_path}: missing Inherits=hicolor")

    cursors_dir = theme_dir / "cursors"
    _check(cursors_dir.is_dir(), f"Missing {cursors_dir}")

    entries = {p.name: p for p in cursors_dir.iterdir()}
    expected_canonical = {s.name for s in cursors.SHAPES}
    expected_symlinks: dict[str, str] = {}
    for spec in cursors.SHAPES:
        for alias in spec.aliases:
            if alias != spec.name:
                expected_symlinks[alias] = spec.name

    _check(
        set(entries.keys()) == expected_canonical | set(expected_symlinks.keys()),
        f"{palette.theme_name}: unexpected cursor directory entries",
    )

    # Check every non-self alias symlink resolves cleanly to its canonical regular file.
    for alias, target in expected_symlinks.items():
        link = entries[alias]
        _check(link.is_symlink(), f"{link}: expected symlink to {target}")
        raw_target = os.readlink(link)
        _check(raw_target == target, f"{link}: points to {raw_target!r}, expected {target!r}")
        resolved = link.resolve(strict=True)
        _check(
            resolved == (cursors_dir / target).resolve(strict=True),
            f"{link}: resolved to {resolved}, expected {target}",
        )

    # Check every canonical XCursor binary thoroughly.
    for spec in cursors.SHAPES:
        path = entries[spec.name]
        _check(path.is_file() and not path.is_symlink(), f"{path}: expected regular file")
        data = path.read_bytes()

        # Verify raw header bytes directly.
        magic, header_len, version, ntoc = struct.unpack_from("<4sIII", data, 0)
        _check(magic == b"Xcur", f"{path}: bad magic {magic!r}")
        _check(header_len == 16, f"{path}: bad header_len {header_len}")
        _check(version == 0x00010000, f"{path}: bad version 0x{version:08x}")

        expected_frames = 12 if spec.animated else 1
        _check(
            ntoc == len(cursors.SIZES) * expected_frames,
            f"{path}: ntoc={ntoc}, expected {len(cursors.SIZES) * expected_frames}",
        )

        images = cursors.decode_xcursor(data)
        _check(len(images) == ntoc, f"{path}: decoded {len(images)} images, expected {ntoc}")

        by_size: dict[int, list[cursors.XCursorImage]] = {sz: [] for sz in cursors.SIZES}
        for img in images:
            _check(img.nominal_size in by_size, f"{path}: unexpected size {img.nominal_size}")
            _check(
                img.width == img.nominal_size and img.height == img.nominal_size,
                f"{path}: dimensions {img.width}x{img.height} != {img.nominal_size}",
            )
            by_size[img.nominal_size].append(img)

        for size in cursors.SIZES:
            frames = by_size[size]
            _check(
                len(frames) == expected_frames,
                f"{path}@{size}: {len(frames)} frames, expected {expected_frames}",
            )
            expected_xhot, expected_yhot = cursors.scaled_hotspot(spec, size)
            _check(
                0 <= expected_xhot < size and 0 <= expected_yhot < size,
                f"{path}@{size}: expected hotspot out of bounds",
            )

            for frame_idx, img in enumerate(frames):
                _check(
                    img.xhot == expected_xhot and img.yhot == expected_yhot,
                    f"{path}@{size}[{frame_idx}]: hotspot ({img.xhot}, {img.yhot}) != "
                    f"({expected_xhot}, {expected_yhot})",
                )
                expected_delay = 60 if spec.animated else 0
                _check(
                    img.delay == expected_delay,
                    f"{path}@{size}[{frame_idx}]: delay {img.delay} != {expected_delay}",
                )

                visible_pixels = 0
                transparent_pixels = 0
                px = img.pixels
                for i in range(0, len(px), 4):
                    b, g, r, a = px[i], px[i + 1], px[i + 2], px[i + 3]
                    # Premultiplied ARGB invariant: every color channel must be <= alpha.
                    _check(
                        b <= a and g <= a and r <= a,
                        f"{path}@{size}[{frame_idx}]: non-premultiplied pixel "
                        f"BGRA=({b},{g},{r},{a}) at pixel {i // 4}",
                    )
                    if a > 0:
                        visible_pixels += 1
                    else:
                        transparent_pixels += 1

                _check(visible_pixels > 0, f"{path}@{size}[{frame_idx}]: blank cursor")
                _check(
                    transparent_pixels > 0,
                    f"{path}@{size}[{frame_idx}]: cursor has no transparent background",
                )

            if spec.animated:
                distinct = {f.pixels for f in frames}
                _check(
                    len(distinct) == expected_frames,
                    f"{path}@{size}: expected {expected_frames} distinct animation frames, got {len(distinct)}",
                )

        # Also verify every alias resolves to this exact binary.
        for alias in spec.aliases:
            _check((cursors_dir / alias).read_bytes() == data, f"{alias}: payload mismatch with {spec.name}")


def verify_determinism() -> None:
    pal = cursors.PALETTES["dark"]
    for name in ("default", "progress"):
        spec = cursors.SHAPES_BY_NAME[name]
        first = cursors.build_cursor_binary(spec, pal, sizes=(24, 48))
        second = cursors.build_cursor_binary(spec, pal, sizes=(24, 48))
        _check(first == second, f"Non-deterministic output for {name}")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        print("usage: test_cursors.py [themes_dir]", file=sys.stderr)
        return 2

    verify_spec()
    verify_scaled_hotspot()
    verify_encoder_unit()

    svg_problems = cursors.check_svgs()
    _check(not svg_problems, "Stale cursor SVGs:\n" + "\n".join(svg_problems))

    if len(args) == 1:
        themes_dir = Path(args[0])
        for variant in cursors.THEME_VARIANTS:
            verify_theme(themes_dir / cursors.PALETTES[variant].theme_name, variant)
        used_libxcursor = verify_libxcursor_if_available(themes_dir)
    else:
        with tempfile.TemporaryDirectory(prefix="phosphor-cursors-test-") as tmp:
            themes_dir = Path(tmp)
            cursors.build_themes(themes_dir)
            for variant in cursors.THEME_VARIANTS:
                verify_theme(themes_dir / cursors.PALETTES[variant].theme_name, variant)
            used_libxcursor = verify_libxcursor_if_available(themes_dir)
        verify_determinism()

    extra = " (including libXcursor check)" if used_libxcursor else ""
    print(f"All cursor checks passed: 35 shapes, 58 aliases, 4 sizes, 2 themes{extra}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
