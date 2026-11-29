#!/usr/bin/env python3
"""Make profile-gitblock.svg compact (half-width 3D Lego + right-side streak stats) and generate its dark-mode variant."""

from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

TARGET_WIDTH = 1280
TARGET_HEIGHT = 555  # Matches 480x208 aspect ratio of profile-metrics.svg

OCTICONS = {
    "calendar": (
        "M4.75 0a.75.75 0 0 1 .75.75V2h5V.75a.75.75 0 0 1 1.5 0V2h1.25"
        "c.966 0 1.75.784 1.75 1.75v10.5A1.75 1.75 0 0 1 13.25 16H2.75"
        "A1.75 1.75 0 0 1 1 14.25V3.75C1 2.784 1.784 2 2.75 2H4V.75"
        "A.75.75 0 0 1 4.75 0ZM2.5 7.5v6.75c0 .138.112.25.25.25h10.5"
        "a.25.25 0 0 0 .25-.25V7.5Zm10.75-4H2.75a.25.25 0 0 0-.25.25V6"
        "h11V3.75a.25.25 0 0 0-.25-.25Z"
    ),
    "flame": (
        "M7.998 14.5c2.832 0 5-1.98 5-4.5 0-1.463-.68-2.19-1.879-3.383"
        "l-.036-.037c-1.013-1.008-2.3-2.29-2.834-4.434-.322.256-.63.579-.864.953"
        "-.432.696-.621 1.58-.046 2.73.473.947.67 2.284-.278 3.232"
        "-.61.61-1.545.84-2.403.633a2.788 2.788 0 0 1-1.436-.874A3.21 3.21 0 0 0 3 10"
        "c0 2.53 2.164 4.5 4.998 4.5ZM9.533.753C9.496.34 9.16.009 8.77.146"
        " 7.035.75 4.34 3.187 5.997 6.5c.344.689.285 1.218.003 1.5"
        "-.419.419-1.54.487-2.04-.856-.142-.38-.549-.583-.91-.373"
        "C2.104 7.319 1.5 8.59 1.5 10c0 3.314 2.91 6 6.498 6 3.59 0 6.5-2.686 6.5-6"
        " 0-2.063-1.028-3.176-2.357-4.504C10.979 4.334 9.73 3.084 9.533.753Z"
    ),
    "zap": (
        "M9.504.43a1.516 1.516 0 0 1 2.437 1.713L10.415 5.5h2.123"
        "c1.57 0 2.346 1.909 1.22 3.004l-7.34 7.142a1.249 1.249 0 0 1-.871.354"
        "h-.302a1.25 1.25 0 0 1-1.157-1.723L5.633 10.5H3.462"
        "c-1.57 0-2.346-1.909-1.22-3.004L9.503.429Zm1.047 1.074"
        "L3.286 8.571A.25.25 0 0 0 3.462 9H6.75a.75.75 0 0 1 .694 1.034"
        "l-1.713 4.188 6.982-6.793A.25.25 0 0 0 12.538 7H9.25"
        "a.75.75 0 0 1-.692-1.062l1.993-4.434Z"
    ),
    "pulse": (
        "M6 2c.306 0 .582.187.696.471L10 10.731l1.304-3.26A.751.751 0 0 1 12 7"
        "h3.25a.75.75 0 0 1 0 1.5h-2.742l-1.812 4.528a.751.751 0 0 1-1.392 0"
        "L6 4.77 4.696 8.03A.75.75 0 0 1 4 8.5H.75a.75.75 0 0 1 0-1.5h2.742"
        "l1.812-4.529A.751.751 0 0 1 6 2Z"
    ),
}

DARK_REPLACEMENTS = [
    (".fill-fg { fill: #00000f; }", ".fill-fg { fill: #e6edf3; }"),
    (".stroke-fg { stroke: #00000f; }", ".stroke-fg { stroke: #e6edf3; }"),
    (".fill-bg { fill: #ffffff; }", ".fill-bg { fill: transparent; }"),
    (".stroke-bg { stroke: #ffffff; }", ".stroke-bg { stroke: #0d1117; }"),
    (".fill-strong { fill: #111133; }", ".fill-strong { fill: #ffffff; }"),
    (".fill-weak { fill: gray; }", ".fill-weak { fill: #8b949e; }"),
    (".stroke-weak { stroke: gray; }", ".stroke-weak { stroke: #484f58; }"),
    (".cont-top-bg-0 { fill: #f8f8f8; }", ".cont-top-bg-0 { fill: #2d333b; }"),
    (".cont-top-fg-0 { fill: #aaaaaa; }", ".cont-top-fg-0 { fill: #484f58; }"),
    (".cont-right-bg-0 { fill: rgb(174, 174, 174); }", ".cont-right-bg-0 { fill: #1c2128; }"),
    (".cont-right-fg-0 { fill: rgb(119, 119, 119); }", ".cont-right-fg-0 { fill: #10141a; }"),
    (".cont-left-bg-0 { fill: rgb(207, 207, 207); }", ".cont-left-bg-0 { fill: #22272e; }"),
    (".cont-left-fg-0 { fill: rgb(142, 142, 142); }", ".cont-left-fg-0 { fill: #161b22; }"),
]

FONT_STACK = '-apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif'


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _tag(name: str) -> str:
    return f"{{{SVG_NS}}}{name}"


def load_stats(stats_path: Path) -> dict:
    if stats_path.exists():
        try:
            return json.loads(stats_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def transform_gitblock_svg(raw_svg: str, stats: dict) -> str:
    root = ET.fromstring(raw_svg)
    root.attrib["width"] = str(TARGET_WIDTH)
    root.attrib["height"] = str(TARGET_HEIGHT)
    root.attrib["viewBox"] = f"0 0 {TARGET_WIDTH} {TARGET_HEIGHT}"

    to_remove = []
    lego_group = None

    for child in list(root):
        local = _local(child.tag)

        # Resize background rect
        if local == "rect" and child.attrib.get("class") == "fill-bg":
            child.attrib["width"] = str(TARGET_WIDTH)
            child.attrib["height"] = str(TARGET_HEIGHT)
            continue

        if local != "g":
            continue

        cid = child.attrib.get("id", "")
        if cid in ("custom-calendar-header", "custom-calendar-stats"):
            to_remove.append(child)
            continue

        all_text = "".join(child.itertext())
        transform = child.attrib.get("transform", "")

        # 1. Remove radar chart group
        if "Commit" in all_text and "PullReq" in all_text:
            to_remove.append(child)
            continue

        # 2. Remove language donut chart group
        if transform == "translate(40, 520)" or any(
            _local(el.tag) == "path" and "A117,117" in el.attrib.get("d", "")
            for el in child.iter()
        ):
            to_remove.append(child)
            continue

        # 3. Remove old footer/date group
        if "contributions" in all_text or any(
            _local(el.tag) == "text"
            and (
                (el.attrib.get("x") == "1260" and el.attrib.get("y") == "20")
                or el.attrib.get("id") == "calendar-date-range"
            )
            for el in child
        ):
            to_remove.append(child)
            continue

        # 4. Identify the 371-day Lego blocks group
        if len(child) >= 300 or cid == "lego-blocks-scaled":
            lego_group = child

    for el in to_remove:
        root.remove(el)

    # Scale Lego blocks idempotently to occupy ~51% (left half) of the right column
    if lego_group is not None:
        lego_group.attrib["id"] = "lego-blocks-scaled"
        lego_group.attrib["transform"] = "translate(32, 32) scale(0.55)"

    # Inject matching blue [calendar] Contributions calendar header
    header_g = ET.Element(_tag("g"), {"id": "custom-calendar-header"})
    icon_g = ET.SubElement(header_g, _tag("g"), {"transform": "translate(43, 44) scale(2.5)"})
    ET.SubElement(
        icon_g,
        _tag("path"),
        {"fill": "#2f81f7", "fill-rule": "evenodd", "d": OCTICONS["calendar"]},
    )

    title_el = ET.SubElement(
        header_g,
        _tag("text"),
        {
            "x": "101",
            "y": "76",
            "fill": "#2f81f7",
            "style": f"font-family: {FONT_STACK}; font-size: 38.7px; font-weight: 600;",
        },
    )
    title_el.text = "Contributions calendar"
    root.append(header_g)

    # Inject right-half contribution streak & daily commit stats (like reference screenshot)
    if stats:
        stats_g = ET.Element(_tag("g"), {"id": "custom-calendar-stats"})
        cur_streak = int(stats.get("current_streak", 0))
        best_streak = int(stats.get("longest_streak", 0))
        avg_day = float(stats.get("avg_per_day", 0.0))

        cur_unit = "day" if cur_streak == 1 else "days"
        best_unit = "day" if best_streak == 1 else "days"
        rows = [
            ("flame", f"Current streak {cur_streak} {cur_unit}"),
            ("zap", f"Longest streak {best_streak} {best_unit}"),
            ("pulse", f"~{avg_day:.2f} commits per day"),
        ]

        start_y = 240
        pitch_y = 64
        for idx, (icon_name, label) in enumerate(rows):
            ty = start_y + idx * pitch_y
            iy = ty - 29
            ig = ET.SubElement(stats_g, _tag("g"), {"transform": f"translate(752, {iy}) scale(2.3333)"})
            ET.SubElement(
                ig,
                _tag("path"),
                {"fill": "#7d8590", "fill-rule": "evenodd", "d": OCTICONS[icon_name]},
            )
            tel = ET.SubElement(
                stats_g,
                _tag("text"),
                {
                    "x": "810",
                    "y": str(ty),
                    "fill": "#7d8590",
                    "style": f"font-family: {FONT_STACK}; font-size: 33.3px; font-weight: 400;",
                },
            )
            tel.text = label
        root.append(stats_g)

    return ET.tostring(root, encoding="unicode")


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("profile-3d-contrib/profile-gitblock.svg")
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("profile-3d-contrib/profile-gitblock-dark.svg")
    stats_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("profile-3d-contrib/metrics.json")

    stats = load_stats(stats_path)
    cleaned_light = transform_gitblock_svg(src.read_text(encoding="utf-8"), stats)
    src.write_text(cleaned_light, encoding="utf-8")

    dark_svg = cleaned_light
    for old, new in DARK_REPLACEMENTS:
        dark_svg = dark_svg.replace(old, new, 1)
    dst.write_text(dark_svg, encoding="utf-8")

    print(f"Updated {src} and {dst} ({TARGET_WIDTH}x{TARGET_HEIGHT})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
