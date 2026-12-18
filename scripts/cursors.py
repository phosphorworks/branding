#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: CC-BY-SA-4.0
"""Generate canonical Phosphor cursor SVGs and XCursor themes.

Defines all 35 cursor shapes (the 34 wp_cursor_shape_v1 shapes plus dnd-ask) on
a 24 by 24 logical grid, matching design-language's CursorShapes.qml and
CursorGlyph.qml specification. Supports two themes:

- Phosphor (dark)
- Phosphor-Light (light)

Usage:

    python3 scripts/cursors.py --svg              # write svg/cursor/{dark,light}/
    python3 scripts/cursors.py --check            # fail if svg/cursor/ is out of date
    python3 scripts/cursors.py --build <out_dir>  # build XCursor themes into <out_dir>

Standard library only. Building XCursor themes requires rsvg-convert (librsvg).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parent.parent
SVG_CURSOR_DIR = ROOT / "svg" / "cursor"

GRID_SIZE = 24
SIZES: tuple[int, ...] = (24, 32, 48, 64)
ANIM_FRAMES = 12
ANIM_FRAME_DELAY_MS = 60

XCURSOR_MAGIC = b"Xcur"
XCURSOR_FILE_HEADER_LEN = 16
XCURSOR_FILE_VERSION = 0x00010000
XCURSOR_FILE_TOC_LEN = 12
XCURSOR_IMAGE_TYPE = 0xFFFD0002
XCURSOR_IMAGE_VERSION = 1
XCURSOR_IMAGE_HEADER_LEN = 36


@dataclass(frozen=True)
class ThemePalette:
    variant: str
    theme_name: str
    comment: str
    body: str
    rim: str
    detail: tuple[str, float]
    lens_bg: tuple[str, float]
    track: tuple[str, float]
    focus: str
    accent: str
    success: str
    purple: str
    danger: str
    ink: str

    def role_color(self, role: str) -> str:
        if role == "accent":
            return self.accent
        if role == "success":
            return self.success
        if role == "purple":
            return self.purple
        if role == "danger":
            return self.danger
        return self.focus


# Exact color values from Theme.palettes.dark / Theme.palettes.light and CursorShapes.palette().
PALETTES: dict[str, ThemePalette] = {
    "dark": ThemePalette(
        variant="dark",
        theme_name="Phosphor",
        comment="Phosphor dark cursor theme",
        body="#070F22",
        rim="#E6EDFF",
        detail=("#E6EDFF", 0.36),
        lens_bg=("#0B1730", 0.86),
        track=("#E6EDFF", 0.22),
        focus="#22D3EE",
        accent="#3B82F6",
        success="#34D399",
        purple="#A855F7",
        danger="#F43F5E",
        ink="#050916",
    ),
    "light": ThemePalette(
        variant="light",
        theme_name="Phosphor-Light",
        comment="Phosphor light cursor theme",
        body="#F8FAFC",
        rim="#0B1730",
        detail=("#0B1730", 0.28),
        lens_bg=("#FFFFFF", 0.90),
        track=("#0B1730", 0.18),
        focus="#0E7490",
        accent="#2563EB",
        success="#059669",
        purple="#9333EA",
        danger="#E11D48",
        ink="#FFFFFF",
    ),
}

THEME_VARIANTS: tuple[str, ...] = ("dark", "light")
THEME_NAMES: tuple[str, ...] = tuple(PALETTES[v].theme_name for v in THEME_VARIANTS)


@dataclass(frozen=True)
class BadgeSpec:
    kind: str  # "circle" or "rect"
    role: str
    glyph: str
    glyph_stroke: bool = True
    glyph_width: float = 1.35
    cx: float = 0.0
    cy: float = 0.0
    r: float = 0.0
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    dot: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class SpinnerSpec:
    cx: float
    cy: float
    outer_r: float
    arc_r: float
    arc_width: float
    sweep: float
    core_r: float = 0.0


@dataclass(frozen=True)
class LensSpec:
    cx: float
    cy: float
    r: float
    role: str
    glyph: str
    glyph_width: float = 1.55


@dataclass(frozen=True)
class PipSpec:
    cx: float
    cy: float
    r: float
    role: str


@dataclass(frozen=True)
class ProhibitedSpec:
    cx: float
    cy: float
    r: float
    stroke_width: float = 2.1


@dataclass(frozen=True)
class CursorSpec:
    name: str
    wp_id: int
    wp_name: str
    group: str
    hx: int
    hy: int
    aliases: tuple[str, ...]
    body: str = ""
    detail: str = ""
    badge: BadgeSpec | None = None
    spinner: SpinnerSpec | None = None
    lens: LensSpec | None = None
    pip: PipSpec | None = None
    prohibited: ProhibitedSpec | None = None
    animated: bool = False
    frame_count: int = 1
    frame_delay_ms: int = 0


def _fmt(n: float) -> str:
    rounded = math.floor(n * 100.0 + 0.5) / 100.0
    if rounded == 0.0:
        return "0"
    text = f"{rounded:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _poly(points: list[tuple[float, float]]) -> str:
    parts = [
        f"{'M' if i == 0 else 'L'}{_fmt(x)} {_fmt(y)}"
        for i, (x, y) in enumerate(points)
    ]
    return "".join(parts) + "Z"


def _rot_poly(points: list[tuple[float, float]], deg: float, scale: float = 1.0) -> str:
    rad = math.radians(deg)
    c = math.cos(rad)
    s = math.sin(rad)
    rotated: list[tuple[float, float]] = []
    for px, py in points:
        dx = (px - 12.0) * scale
        dy = (py - 12.0) * scale
        rotated.append((12.0 + dx * c - dy * s, 12.0 + dx * s + dy * c))
    return _poly(rotated)


def circle_path(cx: float, cy: float, r: float, clockwise: bool = True) -> str:
    # Clockwise winding matches polygon and handle winding so fill-rule="nonzero"
    # keeps overlapping subpaths (such as the zoom ring and handle) completely solid.
    sweep = 1 if clockwise else 0
    return (
        f"M{_fmt(cx - r)} {_fmt(cy)}"
        f"a{_fmt(r)} {_fmt(r)} 0 1 {sweep} {_fmt(2.0 * r)} 0"
        f"a{_fmt(r)} {_fmt(r)} 0 1 {sweep} {_fmt(-2.0 * r)} 0Z"
    )


def rounded_rect_path(x: float, y: float, w: float, h: float, r: float) -> str:
    rx = min(r, w / 2.0, h / 2.0)
    return (
        f"M{_fmt(x + rx)} {_fmt(y)}"
        f"h{_fmt(w - 2.0 * rx)}"
        f"a{_fmt(rx)} {_fmt(rx)} 0 0 1 {_fmt(rx)} {_fmt(rx)}"
        f"v{_fmt(h - 2.0 * rx)}"
        f"a{_fmt(rx)} {_fmt(rx)} 0 0 1 {_fmt(-rx)} {_fmt(rx)}"
        f"h{_fmt(-(w - 2.0 * rx))}"
        f"a{_fmt(rx)} {_fmt(rx)} 0 0 1 {_fmt(-rx)} {_fmt(-rx)}"
        f"v{_fmt(-(h - 2.0 * rx))}"
        f"a{_fmt(rx)} {_fmt(rx)} 0 0 1 {_fmt(rx)} {_fmt(-rx)}Z"
    )


def arc_path(cx: float, cy: float, r: float, start_deg: float, sweep_deg: float) -> str:
    start_rad = math.radians(start_deg)
    end_rad = math.radians(start_deg + sweep_deg)
    x1 = cx + r * math.cos(start_rad)
    y1 = cy + r * math.sin(start_rad)
    x2 = cx + r * math.cos(end_rad)
    y2 = cy + r * math.sin(end_rad)
    large_arc = 1 if abs(sweep_deg) > 180.0 else 0
    sweep_flag = 1 if sweep_deg > 0.0 else 0
    return f"M{_fmt(x1)} {_fmt(y1)}A{_fmt(r)} {_fmt(r)} 0 {large_arc} {sweep_flag} {_fmt(x2)} {_fmt(y2)}"


def _build_shapes() -> tuple[CursorSpec, ...]:
    full_arrow = "M4.0 3.0L4.0 17.8L7.9 14.3L10.8 20.6L13.1 19.5L10.2 13.3L15.6 13.3Z"
    compact_arrow = "M4.0 3.0L4.0 15.2L7.5 12.1L13.1 12.1Z"

    axis_pts = [
        (2.6, 12.0), (7.2, 7.6), (7.2, 10.6), (16.8, 10.6), (16.8, 7.6),
        (21.4, 12.0), (16.8, 16.4), (16.8, 13.4), (7.2, 13.4), (7.2, 16.4),
    ]
    edge_arrow_pts = [
        (12.0, 3.0), (16.8, 8.0), (13.5, 8.0), (13.5, 14.8),
        (10.5, 14.8), (10.5, 8.0), (7.2, 8.0),
    ]
    edge_bar_pts = [(5.4, 17.6), (18.6, 17.6), (18.6, 20.0), (5.4, 20.0)]
    corner_arrow_pts = [
        (4.0, 4.0), (11.2, 4.0), (8.8, 6.4), (14.0, 11.6),
        (11.6, 14.0), (6.4, 8.8), (4.0, 11.2),
    ]
    corner_bracket_pts = [
        (17.4, 9.8), (19.8, 9.8), (19.8, 19.8), (9.8, 19.8), (9.8, 17.4), (17.4, 17.4),
    ]
    split_pts = [
        (10.7, 3.6), (13.3, 3.6), (13.3, 10.6), (16.8, 10.6), (16.8, 7.6),
        (21.4, 12.0), (16.8, 16.4), (16.8, 13.4), (13.3, 13.4), (13.3, 20.4),
        (10.7, 20.4), (10.7, 13.4), (7.2, 13.4), (7.2, 16.4), (2.6, 12.0),
        (7.2, 7.6), (7.2, 10.6), (10.7, 10.6),
    ]
    scroll_chev_pts = [
        (12.0, 2.8), (15.4, 6.6), (13.3, 6.6), (12.0, 5.2), (10.7, 6.6), (8.6, 6.6),
    ]

    def edge_resize(deg: float) -> str:
        return _rot_poly(edge_arrow_pts, deg, 1.0) + _rot_poly(edge_bar_pts, deg, 1.0)

    def corner_resize(deg: float) -> str:
        return _rot_poly(corner_arrow_pts, deg, 1.0) + _rot_poly(corner_bracket_pts, deg, 1.0)

    zoom_body = circle_path(10.0, 10.0, 6.6) + "M15.4 13.6L20.4 18.6A1.35 1.35 0 0 1 18.5 20.5L13.5 15.5Z"
    text_beam = "M7.6 3.0H16.4V5.1H13.1V18.9H16.4V21.0H7.6V18.9H10.9V5.1H7.6Z"
    v_text_beam = "M3.0 7.6H5.1V10.9H18.9V7.6H21.0V16.4H18.9V13.1H5.1V16.4H3.0Z"
    crosshair_arms = (
        rounded_rect_path(11.0, 2.8, 2.0, 6.2, 0.5)
        + rounded_rect_path(11.0, 15.0, 2.0, 6.2, 0.5)
        + rounded_rect_path(2.8, 11.0, 6.2, 2.0, 0.5)
        + rounded_rect_path(15.0, 11.0, 6.2, 2.0, 0.5)
    )
    move_path = (
        "M12 2.6L16.0 6.8H13.3V10.7H17.2V8.0L21.4 12L17.2 16.0V13.3H13.3V17.2H16.0"
        "L12 21.4L8.0 17.2H10.7V13.3H6.8V16.0L2.6 12L6.8 8.0V10.7H10.7V6.8H8.0Z"
    )
    all_scroll_path = (
        _rot_poly(scroll_chev_pts, 0.0, 1.0)
        + _rot_poly(scroll_chev_pts, 90.0, 1.0)
        + _rot_poly(scroll_chev_pts, 180.0, 1.0)
        + _rot_poly(scroll_chev_pts, 270.0, 1.0)
        + circle_path(12.0, 12.0, 2.8)
    )
    pointer_hand = (
        "M7.7 4.1A1.3 1.3 0 0 1 10.3 4.1V9.3A1.3 1.3 0 0 1 12.9 9.3V10.1"
        "A1.3 1.3 0 0 1 15.5 10.1V11.0A1.25 1.25 0 0 1 18.0 11.0V15.4"
        "Q18.0 18.8 15.8 20.4H9.6Q8.0 19.6 6.8 17.4L4.2 13.0A1.35 1.35 0 0 1 6.4 11.3L7.7 12.7Z"
    )
    pointer_detail = "M10.3 9.4V12.4M12.9 10.2V12.8M15.5 11.1V13.3"

    grab_hand = (
        "M7.4 6.2A1.15 1.15 0 0 1 9.7 6.2V8.2V4.9A1.15 1.15 0 0 1 12.0 4.9V8.0V5.6"
        "A1.15 1.15 0 0 1 14.3 5.6V8.6V7.5A1.15 1.15 0 0 1 16.6 7.5V15.2"
        "Q16.6 18.5 14.7 20.0H9.3Q7.7 19.1 6.5 17.0L4.1 12.9A1.25 1.25 0 0 1 6.1 11.3L7.4 12.6Z"
    )
    grab_detail = "M9.7 8.0V12.0M12.0 7.8V12.0M14.3 8.4V12.2"

    grabbing_hand = (
        "M7.3 8.8A1.25 1.25 0 0 1 9.8 8.4A1.25 1.25 0 0 1 12.3 8.2"
        "A1.25 1.25 0 0 1 14.8 8.6A1.2 1.2 0 0 1 17.2 9.4V15.0"
        "Q17.2 18.2 15.2 19.6H9.2Q7.4 18.6 6.4 16.4L5.0 13.4A1.2 1.2 0 0 1 6.9 11.9L7.3 12.3Z"
    )
    grabbing_detail = "M9.8 8.6V12.2M12.3 8.4V12.2M14.8 8.9V12.2"

    return (
        # 1. Primary and status (6)
        CursorSpec(
            name="default",
            wp_id=1,
            wp_name="default",
            group="primary",
            hx=4,
            hy=3,
            aliases=("left_ptr", "arrow", "top_left_arrow"),
            body=full_arrow,
        ),
        CursorSpec(
            name="context-menu",
            wp_id=2,
            wp_name="context_menu",
            group="primary",
            hx=4,
            hy=3,
            aliases=("context-menu",),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="rect",
                x=11.8,
                y=12.2,
                w=9.2,
                h=8.6,
                r=2.1,
                role="accent",
                glyph="M14.0 14.7H18.8M14.0 16.5H18.8M14.0 18.3H17.4",
                glyph_stroke=True,
                glyph_width=1.3,
            ),
        ),
        CursorSpec(
            name="help",
            wp_id=3,
            wp_name="help",
            group="primary",
            hx=4,
            hy=3,
            aliases=("question_arrow", "whats_this", "left_ptr_help"),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="circle",
                cx=16.4,
                cy=16.4,
                r=4.4,
                role="focus",
                glyph="M15.1 15.1A1.4 1.4 0 1 1 17.2 16.3C16.6 16.6 16.4 16.9 16.4 17.3",
                glyph_stroke=True,
                glyph_width=1.35,
                dot=(16.4, 18.9, 0.7),
            ),
        ),
        CursorSpec(
            name="pointer",
            wp_id=4,
            wp_name="pointer",
            group="primary",
            hx=9,
            hy=3,
            aliases=("hand2", "pointing_hand", "hand1"),
            body=pointer_hand,
            detail=pointer_detail,
        ),
        CursorSpec(
            name="progress",
            wp_id=5,
            wp_name="progress",
            group="primary",
            hx=4,
            hy=3,
            aliases=("left_ptr_watch", "half-busy"),
            animated=True,
            frame_count=ANIM_FRAMES,
            frame_delay_ms=ANIM_FRAME_DELAY_MS,
            body=compact_arrow,
            spinner=SpinnerSpec(
                cx=16.4,
                cy=16.4,
                outer_r=4.5,
                arc_r=2.9,
                arc_width=1.45,
                sweep=235.0,
                core_r=0.0,
            ),
        ),
        CursorSpec(
            name="wait",
            wp_id=6,
            wp_name="wait",
            group="primary",
            hx=12,
            hy=12,
            aliases=("watch", "clock"),
            animated=True,
            frame_count=ANIM_FRAMES,
            frame_delay_ms=ANIM_FRAME_DELAY_MS,
            body="",
            spinner=SpinnerSpec(
                cx=12.0,
                cy=12.0,
                outer_r=8.0,
                arc_r=5.4,
                arc_width=2.1,
                sweep=250.0,
                core_r=1.6,
            ),
        ),
        # 2. Selection and text (4)
        CursorSpec(
            name="cell",
            wp_id=7,
            wp_name="cell",
            group="selection",
            hx=12,
            hy=12,
            aliases=("plus",),
            body="M10.2 3.8H13.8V10.2H20.2V13.8H13.8V20.2H10.2V13.8H3.8V10.2H10.2Z",
        ),
        CursorSpec(
            name="crosshair",
            wp_id=8,
            wp_name="crosshair",
            group="selection",
            hx=12,
            hy=12,
            aliases=("cross", "tcross", "diamond_cross"),
            body=crosshair_arms,
            pip=PipSpec(cx=12.0, cy=12.0, r=1.25, role="focus"),
        ),
        CursorSpec(
            name="text",
            wp_id=9,
            wp_name="text",
            group="selection",
            hx=12,
            hy=12,
            aliases=("xterm", "ibeam"),
            body=text_beam,
        ),
        CursorSpec(
            name="vertical-text",
            wp_id=10,
            wp_name="vertical_text",
            group="selection",
            hx=12,
            hy=12,
            aliases=("vertical-text",),
            body=v_text_beam,
        ),
        # 3. Drag and drop (6)
        CursorSpec(
            name="alias",
            wp_id=11,
            wp_name="alias",
            group="dnd",
            hx=4,
            hy=3,
            aliases=("link", "dnd-link"),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="circle",
                cx=16.4,
                cy=16.4,
                r=4.6,
                role="purple",
                glyph="M14.1 18.5C14.2 16.2 15.7 15.4 18.4 15.4M16.6 13.7L18.6 15.4L16.6 17.1",
                glyph_stroke=True,
                glyph_width=1.45,
            ),
        ),
        CursorSpec(
            name="copy",
            wp_id=12,
            wp_name="copy",
            group="dnd",
            hx=4,
            hy=3,
            aliases=("dnd-copy",),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="circle",
                cx=16.4,
                cy=16.4,
                r=4.4,
                role="success",
                glyph="M16.4 14.1V18.7M14.1 16.4H18.7",
                glyph_stroke=True,
                glyph_width=1.5,
            ),
        ),
        CursorSpec(
            name="move",
            wp_id=13,
            wp_name="move",
            group="dnd",
            hx=12,
            hy=12,
            aliases=("fleur", "size_all", "dnd-move"),
            body=move_path,
        ),
        CursorSpec(
            name="no-drop",
            wp_id=14,
            wp_name="no_drop",
            group="dnd",
            hx=4,
            hy=3,
            aliases=("dnd-no-drop", "forbidden"),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="circle",
                cx=16.4,
                cy=16.4,
                r=4.6,
                role="danger",
                glyph=circle_path(16.4, 16.4, 2.6) + "M14.5 14.5L18.3 18.3",
                glyph_stroke=True,
                glyph_width=1.45,
            ),
        ),
        CursorSpec(
            name="not-allowed",
            wp_id=15,
            wp_name="not_allowed",
            group="dnd",
            hx=12,
            hy=12,
            aliases=("crossed_circle", "circle"),
            body=circle_path(12.0, 12.0, 7.6),
            prohibited=ProhibitedSpec(cx=12.0, cy=12.0, r=5.8, stroke_width=2.1),
        ),
        CursorSpec(
            name="dnd-ask",
            wp_id=35,
            wp_name="dnd_ask",
            group="dnd",
            hx=4,
            hy=3,
            aliases=("dnd-ask",),
            body=compact_arrow,
            badge=BadgeSpec(
                kind="rect",
                x=12.1,
                y=12.1,
                w=8.6,
                h=8.6,
                r=2.4,
                role="purple",
                glyph="M15.1 15.1A1.4 1.4 0 1 1 17.2 16.3C16.6 16.6 16.4 16.9 16.4 17.3",
                glyph_stroke=True,
                glyph_width=1.35,
                dot=(16.4, 18.9, 0.7),
            ),
        ),
        # 4. Grab and pan (2)
        CursorSpec(
            name="grab",
            wp_id=16,
            wp_name="grab",
            group="grab",
            hx=12,
            hy=12,
            aliases=("openhand",),
            body=grab_hand,
            detail=grab_detail,
        ),
        CursorSpec(
            name="grabbing",
            wp_id=17,
            wp_name="grabbing",
            group="grab",
            hx=12,
            hy=12,
            aliases=("closedhand", "dnd-none"),
            body=grabbing_hand,
            detail=grabbing_detail,
        ),
        # 5. Directional and axis resize (12)
        CursorSpec(
            name="n-resize",
            wp_id=19,
            wp_name="n_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("top_side",),
            body=edge_resize(0.0),
        ),
        CursorSpec(
            name="s-resize",
            wp_id=22,
            wp_name="s_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("bottom_side",),
            body=edge_resize(180.0),
        ),
        CursorSpec(
            name="e-resize",
            wp_id=18,
            wp_name="e_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("right_side",),
            body=edge_resize(90.0),
        ),
        CursorSpec(
            name="w-resize",
            wp_id=25,
            wp_name="w_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("left_side",),
            body=edge_resize(270.0),
        ),
        CursorSpec(
            name="ne-resize",
            wp_id=20,
            wp_name="ne_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("top_right_corner",),
            body=corner_resize(90.0),
        ),
        CursorSpec(
            name="nw-resize",
            wp_id=21,
            wp_name="nw_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("top_left_corner",),
            body=corner_resize(0.0),
        ),
        CursorSpec(
            name="se-resize",
            wp_id=23,
            wp_name="se_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("bottom_right_corner",),
            body=corner_resize(180.0),
        ),
        CursorSpec(
            name="sw-resize",
            wp_id=24,
            wp_name="sw_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("bottom_left_corner",),
            body=corner_resize(270.0),
        ),
        CursorSpec(
            name="ew-resize",
            wp_id=26,
            wp_name="ew_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("sb_h_double_arrow", "size_hor", "h_double_arrow"),
            body=_rot_poly(axis_pts, 0.0, 1.0),
        ),
        CursorSpec(
            name="ns-resize",
            wp_id=27,
            wp_name="ns_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("sb_v_double_arrow", "size_ver", "v_double_arrow"),
            body=_rot_poly(axis_pts, 90.0, 1.0),
        ),
        CursorSpec(
            name="nesw-resize",
            wp_id=28,
            wp_name="nesw_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("size_bdiag", "fd_double_arrow"),
            body=_rot_poly(axis_pts, -45.0, 1.06),
        ),
        CursorSpec(
            name="nwse-resize",
            wp_id=29,
            wp_name="nwse_resize",
            group="resize",
            hx=12,
            hy=12,
            aliases=("size_fdiag", "bd_double_arrow"),
            body=_rot_poly(axis_pts, 45.0, 1.06),
        ),
        # 6. Split, scroll and zoom (5)
        CursorSpec(
            name="col-resize",
            wp_id=30,
            wp_name="col_resize",
            group="split-zoom",
            hx=12,
            hy=12,
            aliases=("split_h",),
            body=_rot_poly(split_pts, 0.0, 1.0),
        ),
        CursorSpec(
            name="row-resize",
            wp_id=31,
            wp_name="row_resize",
            group="split-zoom",
            hx=12,
            hy=12,
            aliases=("split_v",),
            body=_rot_poly(split_pts, 90.0, 1.0),
        ),
        CursorSpec(
            name="all-scroll",
            wp_id=32,
            wp_name="all_scroll",
            group="split-zoom",
            hx=12,
            hy=12,
            aliases=("all-scroll",),
            body=all_scroll_path,
            pip=PipSpec(cx=12.0, cy=12.0, r=1.15, role="focus"),
        ),
        CursorSpec(
            name="zoom-in",
            wp_id=33,
            wp_name="zoom_in",
            group="split-zoom",
            hx=10,
            hy=10,
            aliases=("zoom-in",),
            body=zoom_body,
            lens=LensSpec(
                cx=10.0,
                cy=10.0,
                r=4.6,
                role="focus",
                glyph="M10 7.4V12.6M7.4 10H12.6",
                glyph_width=1.55,
            ),
        ),
        CursorSpec(
            name="zoom-out",
            wp_id=34,
            wp_name="zoom_out",
            group="split-zoom",
            hx=10,
            hy=10,
            aliases=("zoom-out",),
            body=zoom_body,
            lens=LensSpec(
                cx=10.0,
                cy=10.0,
                r=4.6,
                role="focus",
                glyph="M7.4 10H12.6",
                glyph_width=1.55,
            ),
        ),
    )


SHAPES: tuple[CursorSpec, ...] = _build_shapes()
SHAPES_BY_NAME: dict[str, CursorSpec] = {s.name: s for s in SHAPES}


def render_svg(spec: CursorSpec, palette: ThemePalette, frame_index: int = 0) -> str:
    """Render one cursor shape (and animation frame) to canonical 24x24 SVG."""
    lines: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">',
    ]

    # 1-2. Body outer rim (paint-order stroke pass) and solid fill.
    if spec.body:
        lines.append(
            f'  <path d="{spec.body}" fill="{palette.rim}" stroke="{palette.rim}" '
            f'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        lines.append(f'  <path d="{spec.body}" fill="{palette.body}"/>')

    # 3. Subtle inner creases on articulated hands.
    if spec.detail:
        detail_color, detail_alpha = palette.detail
        lines.append(
            f'  <path d="{spec.detail}" fill="none" stroke="{detail_color}" '
            f'stroke-opacity="{_fmt(detail_alpha)}" stroke-width="0.75" stroke-linecap="round"/>'
        )

    # 4-5. Translucent lens interior and semantic glyph for zoom cursors.
    if spec.lens is not None:
        lens_color, lens_alpha = palette.lens_bg
        lines.append(
            f'  <circle cx="{_fmt(spec.lens.cx)}" cy="{_fmt(spec.lens.cy)}" r="{_fmt(spec.lens.r)}" '
            f'fill="{lens_color}" fill-opacity="{_fmt(lens_alpha)}"/>'
        )
        lines.append(
            f'  <path d="{spec.lens.glyph}" fill="none" stroke="{palette.role_color(spec.lens.role)}" '
            f'stroke-width="{_fmt(spec.lens.glyph_width)}" stroke-linecap="round"/>'
        )

    # 6. Precision center pip for crosshair and all-scroll.
    if spec.pip is not None:
        lines.append(
            f'  <circle cx="{_fmt(spec.pip.cx)}" cy="{_fmt(spec.pip.cy)}" r="{_fmt(spec.pip.r)}" '
            f'fill="{palette.role_color(spec.pip.role)}"/>'
        )

    # 7. Standalone prohibited ring and diagonal bar for not-allowed.
    if spec.prohibited is not None:
        p = spec.prohibited
        prohibited_d = circle_path(p.cx, p.cy, p.r) + "M7.9 7.9L16.1 16.1"
        lines.append(
            f'  <path d="{prohibited_d}" fill="none" stroke="{palette.danger}" '
            f'stroke-width="{_fmt(p.stroke_width)}" stroke-linecap="round"/>'
        )

    # 8-11. Badge outer rim, semantic fill, contrasting glyph and optional dot.
    if spec.badge is not None:
        b = spec.badge
        badge_d = (
            rounded_rect_path(b.x, b.y, b.w, b.h, b.r)
            if b.kind == "rect"
            else circle_path(b.cx, b.cy, b.r)
        )
        lines.append(
            f'  <path d="{badge_d}" fill="{palette.rim}" stroke="{palette.rim}" '
            f'stroke-width="2.3" stroke-linejoin="round"/>'
        )
        lines.append(f'  <path d="{badge_d}" fill="{palette.role_color(b.role)}"/>')
        if b.glyph_stroke:
            lines.append(
                f'  <path d="{b.glyph}" fill="none" stroke="{palette.ink}" '
                f'stroke-width="{_fmt(b.glyph_width)}" stroke-linecap="round" stroke-linejoin="round"/>'
            )
        else:
            lines.append(f'  <path d="{b.glyph}" fill="{palette.ink}"/>')
        if b.dot is not None:
            dx, dy, dr = b.dot
            lines.append(
                f'  <circle cx="{_fmt(dx)}" cy="{_fmt(dy)}" r="{_fmt(dr)}" fill="{palette.ink}"/>'
            )

    # 12-16. Orbital spinner housing, track, stepped active arc and optional core dot.
    if spec.spinner is not None:
        sp = spec.spinner
        track_color, track_alpha = palette.track
        start_angle = -90.0 + (frame_index % ANIM_FRAMES) * (360.0 / ANIM_FRAMES)
        arc_d = arc_path(sp.cx, sp.cy, sp.arc_r, start_angle, sp.sweep)
        lines.append(
            f'  <circle cx="{_fmt(sp.cx)}" cy="{_fmt(sp.cy)}" r="{_fmt(sp.outer_r)}" '
            f'fill="{palette.rim}" stroke="{palette.rim}" stroke-width="2.4"/>'
        )
        lines.append(
            f'  <circle cx="{_fmt(sp.cx)}" cy="{_fmt(sp.cy)}" r="{_fmt(sp.outer_r)}" '
            f'fill="{palette.body}"/>'
        )
        lines.append(
            f'  <circle cx="{_fmt(sp.cx)}" cy="{_fmt(sp.cy)}" r="{_fmt(sp.arc_r)}" '
            f'fill="none" stroke="{track_color}" stroke-opacity="{_fmt(track_alpha)}" '
            f'stroke-width="{_fmt(sp.arc_width)}"/>'
        )
        lines.append(
            f'  <path d="{arc_d}" fill="none" stroke="{palette.focus}" '
            f'stroke-width="{_fmt(sp.arc_width)}" stroke-linecap="round"/>'
        )
        if sp.core_r > 0.0:
            lines.append(
                f'  <circle cx="{_fmt(sp.cx)}" cy="{_fmt(sp.cy)}" r="{_fmt(sp.core_r)}" '
                f'fill="{palette.focus}"/>'
            )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_rgba(data: bytes) -> tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced PNG image into straight RGBA bytes."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")

    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_parts: list[bytes] = []
    palette_rgb: bytes | None = None
    trns: bytes | None = None

    while pos < len(data):
        length, ctype = struct.unpack_from(">I4s", data, pos)
        pos += 8
        chunk = data[pos : pos + length]
        pos += length + 4  # Skip CRC.
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if bit_depth != 8 or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(
                    f"Unsupported PNG parameters: depth={bit_depth}, interlace={interlace}"
                )
        elif ctype == b"PLTE":
            palette_rgb = chunk
        elif ctype == b"tRNS":
            trns = chunk
        elif ctype == b"IDAT":
            idat_parts.append(chunk)
        elif ctype == b"IEND":
            break

    bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in bpp_map:
        raise ValueError(f"Unsupported PNG color type {color_type}")
    bpp = bpp_map[color_type]
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_parts))
    expected_len = height * (stride + 1)
    if len(raw) != expected_len:
        raise ValueError(f"Unexpected decompressed PNG size: {len(raw)} != {expected_len}")

    recon = bytearray(height * stride)
    prev_row = bytes(stride)
    for y in range(height):
        row_start = y * (stride + 1)
        filt = raw[row_start]
        src = raw[row_start + 1 : row_start + 1 + stride]
        dst = bytearray(stride)
        if filt == 0:
            dst[:] = src
        elif filt == 1:
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                dst[i] = (src[i] + left) & 0xFF
        elif filt == 2:
            for i in range(stride):
                dst[i] = (src[i] + prev_row[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                dst[i] = (src[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                left = dst[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                dst[i] = (src[i] + _paeth_predictor(left, up, up_left)) & 0xFF
        else:
            raise ValueError(f"Unknown PNG filter type {filt}")
        recon[y * stride : (y + 1) * stride] = dst
        prev_row = bytes(dst)

    if color_type == 6:
        return width, height, bytes(recon)

    rgba = bytearray(width * height * 4)
    if color_type == 2:
        for i in range(width * height):
            rgba[4 * i : 4 * i + 3] = recon[3 * i : 3 * i + 3]
            rgba[4 * i + 3] = 255
    elif color_type == 4:
        for i in range(width * height):
            g = recon[2 * i]
            a = recon[2 * i + 1]
            rgba[4 * i : 4 * i + 4] = bytes((g, g, g, a))
    elif color_type == 0:
        for i in range(width * height):
            g = recon[i]
            rgba[4 * i : 4 * i + 4] = bytes((g, g, g, 255))
    elif color_type == 3:
        if palette_rgb is None:
            raise ValueError("Indexed PNG missing PLTE chunk")
        for i in range(width * height):
            idx = recon[i]
            r, g, b = palette_rgb[3 * idx : 3 * idx + 3]
            a = trns[idx] if trns is not None and idx < len(trns) else 255
            rgba[4 * i : 4 * i + 4] = bytes((r, g, b, a))

    return width, height, bytes(rgba)


def rgba_to_xcursor_pixels(rgba: bytes) -> bytes:
    """Convert straight RGBA8888 bytes to premultiplied little-endian ARGB32 (BGRA byte order)."""
    if len(rgba) % 4 != 0:
        raise ValueError("RGBA buffer length must be a multiple of 4")
    out = bytearray(len(rgba))
    for i in range(0, len(rgba), 4):
        r = rgba[i]
        g = rgba[i + 1]
        b = rgba[i + 2]
        a = rgba[i + 3]
        if a == 255:
            out[i] = b
            out[i + 1] = g
            out[i + 2] = r
            out[i + 3] = 255
        elif a == 0:
            # Bytearray is zero-initialized.
            continue
        else:
            out[i] = (b * a + 127) // 255
            out[i + 1] = (g * a + 127) // 255
            out[i + 2] = (r * a + 127) // 255
            out[i + 3] = a
    return bytes(out)


@dataclass(frozen=True)
class XCursorImage:
    nominal_size: int
    width: int
    height: int
    xhot: int
    yhot: int
    delay: int
    pixels: bytes  # Premultiplied ARGB32 in little-endian (BGRA byte order)


def encode_xcursor(images: list[XCursorImage]) -> bytes:
    """Encode XCursorImage frames into a standard XCursor v1.0 binary file."""
    ntoc = len(images)
    offset = XCURSOR_FILE_HEADER_LEN + ntoc * XCURSOR_FILE_TOC_LEN
    toc_parts: list[bytes] = []
    chunk_parts: list[bytes] = []

    for img in images:
        expected_bytes = img.width * img.height * 4
        if len(img.pixels) != expected_bytes:
            raise ValueError(f"Pixel buffer length {len(img.pixels)} != {expected_bytes}")
        if not (0 <= img.xhot < img.width and 0 <= img.yhot < img.height):
            raise ValueError(
                f"Hotspot ({img.xhot}, {img.yhot}) outside {img.width}x{img.height}"
            )
        toc_parts.append(
            struct.pack("<III", XCURSOR_IMAGE_TYPE, img.nominal_size, offset)
        )
        chunk_header = struct.pack(
            "<IIIIIIIII",
            XCURSOR_IMAGE_HEADER_LEN,
            XCURSOR_IMAGE_TYPE,
            img.nominal_size,
            XCURSOR_IMAGE_VERSION,
            img.width,
            img.height,
            img.xhot,
            img.yhot,
            img.delay,
        )
        chunk = chunk_header + img.pixels
        chunk_parts.append(chunk)
        offset += len(chunk)

    file_header = struct.pack(
        "<4sIII",
        XCURSOR_MAGIC,
        XCURSOR_FILE_HEADER_LEN,
        XCURSOR_FILE_VERSION,
        ntoc,
    )
    return b"".join([file_header, *toc_parts, *chunk_parts])


def decode_xcursor(data: bytes) -> list[XCursorImage]:
    """Parse an XCursor v1.0 binary buffer into its image chunks."""
    if len(data) < XCURSOR_FILE_HEADER_LEN:
        raise ValueError("Truncated XCursor header")
    magic, header_len, version, ntoc = struct.unpack_from("<4sIII", data, 0)
    if magic != XCURSOR_MAGIC:
        raise ValueError(f"Invalid XCursor magic: {magic!r}")
    if header_len != XCURSOR_FILE_HEADER_LEN:
        raise ValueError(f"Unexpected XCursor header size: {header_len}")
    if version != XCURSOR_FILE_VERSION:
        raise ValueError(f"Unexpected XCursor version: 0x{version:08x}")

    toc_end = header_len + ntoc * XCURSOR_FILE_TOC_LEN
    if len(data) < toc_end:
        raise ValueError("Truncated XCursor TOC")

    images: list[XCursorImage] = []
    for i in range(ntoc):
        toc_type, toc_subtype, pos = struct.unpack_from(
            "<III", data, header_len + i * XCURSOR_FILE_TOC_LEN
        )
        if toc_type != XCURSOR_IMAGE_TYPE:
            continue
        if pos + XCURSOR_IMAGE_HEADER_LEN > len(data):
            raise ValueError(f"Truncated image chunk header at offset {pos}")
        (
            chunk_header_len,
            chunk_type,
            chunk_subtype,
            chunk_version,
            width,
            height,
            xhot,
            yhot,
            delay,
        ) = struct.unpack_from("<IIIIIIIII", data, pos)
        if chunk_header_len != XCURSOR_IMAGE_HEADER_LEN:
            raise ValueError(f"Unexpected image chunk header length: {chunk_header_len}")
        if chunk_type != XCURSOR_IMAGE_TYPE or chunk_subtype != toc_subtype:
            raise ValueError("Image chunk header does not match TOC entry")
        if chunk_version != XCURSOR_IMAGE_VERSION:
            raise ValueError(f"Unexpected image chunk version: {chunk_version}")
        pixel_start = pos + chunk_header_len
        pixel_end = pixel_start + width * height * 4
        if pixel_end > len(data):
            raise ValueError(f"Truncated image pixel payload at offset {pos}")
        images.append(
            XCursorImage(
                nominal_size=chunk_subtype,
                width=width,
                height=height,
                xhot=xhot,
                yhot=yhot,
                delay=delay,
                pixels=data[pixel_start:pixel_end],
            )
        )
    return images


def rasterize_svg(svg_text: str, size: int, rsvg_bin: str = "rsvg-convert") -> bytes:
    """Rasterize SVG XML to straight RGBA bytes at size x size using rsvg-convert."""
    proc = subprocess.run(
        [
            rsvg_bin,
            "--width",
            str(size),
            "--height",
            str(size),
            "--keep-aspect-ratio",
            "--format",
            "png",
        ],
        input=svg_text.encode("utf-8"),
        capture_output=True,
        check=True,
        timeout=30,
    )
    width, height, rgba = decode_png_rgba(proc.stdout)
    if width != size or height != size:
        raise RuntimeError(f"rsvg-convert returned {width}x{height}, expected {size}x{size}")
    return rgba


def scaled_hotspot(spec: CursorSpec, size: int) -> tuple[int, int]:
    return (
        min(size - 1, (spec.hx * size + GRID_SIZE // 2) // GRID_SIZE),
        min(size - 1, (spec.hy * size + GRID_SIZE // 2) // GRID_SIZE),
    )


def build_cursor_binary(
    spec: CursorSpec,
    palette: ThemePalette,
    sizes: tuple[int, ...] = SIZES,
    rsvg_bin: str = "rsvg-convert",
) -> bytes:
    """Rasterize every size and frame of one cursor shape into an XCursor binary."""
    images: list[XCursorImage] = []
    frames = spec.frame_count if spec.animated else 1
    delay = spec.frame_delay_ms if spec.animated else 0

    for size in sizes:
        xhot, yhot = scaled_hotspot(spec, size)
        for frame in range(frames):
            svg_text = render_svg(spec, palette, frame_index=frame)
            rgba = rasterize_svg(svg_text, size, rsvg_bin=rsvg_bin)
            pixels = rgba_to_xcursor_pixels(rgba)
            images.append(
                XCursorImage(
                    nominal_size=size,
                    width=size,
                    height=size,
                    xhot=xhot,
                    yhot=yhot,
                    delay=delay,
                    pixels=pixels,
                )
            )
    return encode_xcursor(images)


def build_themes(
    out_dir: Path,
    variants: tuple[str, ...] = THEME_VARIANTS,
    sizes: tuple[int, ...] = SIZES,
    workers: int | None = None,
) -> list[Path]:
    """Build complete XCursor theme directories under out_dir."""
    rsvg_bin = shutil.which("rsvg-convert")
    if rsvg_bin is None:
        raise RuntimeError("rsvg-convert is not in PATH. Install librsvg2-bin.")

    jobs: list[tuple[ThemePalette, CursorSpec]] = [
        (PALETTES[variant], spec)
        for variant in variants
        for spec in SHAPES
    ]

    max_workers = workers or min(8, os.cpu_count() or 4)
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(
            pool.map(
                lambda job: build_cursor_binary(job[1], job[0], sizes=sizes, rsvg_bin=rsvg_bin),
                jobs,
            )
        )

    theme_dirs: list[Path] = []
    for variant in variants:
        palette = PALETTES[variant]
        theme_dir = out_dir / palette.theme_name
        cursors_dir = theme_dir / "cursors"
        if theme_dir.exists():
            shutil.rmtree(theme_dir)
        cursors_dir.mkdir(parents=True, exist_ok=True)
        index_theme = (
            "[Icon Theme]\n"
            f"Name={palette.theme_name}\n"
            f"Comment={palette.comment}\n"
            "Inherits=hicolor\n"
        )
        (theme_dir / "index.theme").write_text(index_theme, encoding="utf-8")
        theme_dirs.append(theme_dir)

    for (palette, spec), binary in zip(jobs, results, strict=True):
        cursors_dir = out_dir / palette.theme_name / "cursors"
        canonical_path = cursors_dir / spec.name
        if canonical_path.exists() or canonical_path.is_symlink():
            raise RuntimeError(f"Canonical cursor collision for {spec.name!r} in {palette.theme_name}")
        canonical_path.write_bytes(binary)

    for palette, spec in jobs:
        cursors_dir = out_dir / palette.theme_name / "cursors"
        for alias in spec.aliases:
            if alias == spec.name:
                continue
            link_path = cursors_dir / alias
            if link_path.exists() or link_path.is_symlink():
                raise RuntimeError(f"Alias collision for {alias!r} in {palette.theme_name}")
            os.symlink(spec.name, link_path)

    return theme_dirs


def expected_svgs() -> dict[Path, str]:
    """Return the complete map of canonical cursor SVG files under svg/cursor/."""
    files: dict[Path, str] = {}
    for variant in THEME_VARIANTS:
        palette = PALETTES[variant]
        for spec in SHAPES:
            path = SVG_CURSOR_DIR / variant / f"{spec.name}.svg"
            files[path] = render_svg(spec, palette, frame_index=0)
    return files


def write_svgs() -> int:
    expected = expected_svgs()
    for variant in THEME_VARIANTS:
        variant_dir = SVG_CURSOR_DIR / variant
        variant_dir.mkdir(parents=True, exist_ok=True)
        for existing in sorted(variant_dir.glob("*.svg")):
            if existing not in expected:
                existing.unlink()
    for path, content in expected.items():
        path.write_text(content, encoding="utf-8")
    return len(expected)


def check_svgs() -> list[str]:
    expected = expected_svgs()
    problems: list[str] = []
    for path, content in sorted(expected.items()):
        rel = path.relative_to(ROOT).as_posix()
        if not path.exists():
            problems.append(f"{rel}: missing cursor SVG (run python3 scripts/cursors.py --svg)")
        elif path.read_text(encoding="utf-8") != content:
            problems.append(f"{rel}: cursor SVG is out of date (run python3 scripts/cursors.py --svg)")
    for variant in THEME_VARIANTS:
        variant_dir = SVG_CURSOR_DIR / variant
        if not variant_dir.exists():
            continue
        for existing in sorted(variant_dir.glob("*.svg")):
            if existing not in expected:
                rel = existing.relative_to(ROOT).as_posix()
                problems.append(f"{rel}: unexpected cursor SVG")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Phosphor cursor SVGs and XCursor themes.")
    parser.add_argument(
        "--svg",
        action="store_true",
        help="Write canonical SVG sources into svg/cursor/{dark,light}/.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check that svg/cursor/{dark,light}/ matches the generator.",
    )
    parser.add_argument(
        "--build",
        type=Path,
        metavar="OUT_DIR",
        help="Build Phosphor and Phosphor-Light XCursor themes into OUT_DIR.",
    )
    args = parser.parse_args(argv)

    if args.check and (args.svg or args.build is not None):
        parser.error("--check cannot be combined with --svg or --build")

    if not (args.svg or args.check or args.build):
        args.svg = True

    if args.check:
        problems = check_svgs()
        for problem in problems:
            print(problem)
        return 1 if problems else 0

    if args.svg:
        count = write_svgs()
        print(f"Wrote {count} cursor SVGs under {SVG_CURSOR_DIR.relative_to(ROOT)}")

    if args.build is not None:
        theme_dirs = build_themes(args.build)
        for theme_dir in theme_dirs:
            print(f"Built XCursor theme at {theme_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
