#!/usr/bin/env python3
"""Generate lowlighter/metrics-inspired 16Personalities SVG cards (wide, bars, gauges) using only Python stdlib."""

from __future__ import annotations

import argparse
import html
import math
import re
import subprocess
import urllib.request
from pathlib import Path

DEFAULT_PROFILE = {
    "url": "https://www.16personalities.com/profiles/intp-a/m/f9bj51uj8",
    "code": "INTP-A",
    "archetype": "Logician",
    "role": "Analyst",
    "strategy": "Confident Individualism",
    "avatar_url": "https://www.16personalities.com/static/images/personality-types/avatars/intp-logician-male.svg?v=3",
    "description": [
        "Innovative inventors with an unquenchable thirst for",
        "knowledge. Flexible thinkers who enjoy approaching",
        "life unconventionally, often seeking unlikely paths.",
    ],
    "traits": [
        {"axis": "Energy", "label": "Introverted", "pct": 72, "color": "#4298b4"},
        {"axis": "Mind", "label": "Intuitive", "pct": 74, "color": "#e4ae3a"},
        {"axis": "Nature", "label": "Thinking", "pct": 64, "color": "#33a474"},
        {"axis": "Tactics", "label": "Prospecting", "pct": 68, "color": "#88619a"},
        {"axis": "Identity", "label": "Assertive", "pct": 76, "color": "#f25e62"},
    ],
}

FONT_STACK = '-apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif'
MONO_STACK = 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace'


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "pussinbits-profile-16p"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8")
    except Exception:
        return subprocess.check_output(["curl", "-fsSL", url], text=True, timeout=20)


def extract_avatar_from_existing(existing_svg_path: Path) -> tuple[str, float, float] | None:
    """Extract already-embedded avatar nested <svg> from an existing generated SVG (offline reuse)."""
    if not existing_svg_path.exists():
        return None
    text = existing_svg_path.read_text(encoding="utf-8")
    m = re.search(r'<svg\s+x="[^"]+"\s+y="[^"]+"\s+width="[^"]+"\s+height="[^"]+"\s+viewBox="([^"]+)">(.*?)</svg>', text, re.S)
    if not m:
        return None
    nums = [float(x) for x in m.group(1).replace(",", " ").split()]
    return m.group(2).strip(), nums[2], nums[3]


def extract_inner_svg(raw_svg: str, prefix: str = "p16_") -> tuple[str, float, float]:
    m_open = re.search(r"<svg\b([^>]*)>", raw_svg, flags=re.DOTALL)
    m_close = re.search(r"</svg>\s*$", raw_svg)
    if not m_open or not m_close:
        raise ValueError("Unexpected avatar SVG structure")

    attrs = m_open.group(1)
    vb_m = re.search(r'viewBox="([^"]+)"', attrs)
    if vb_m:
        nums = [float(x) for x in vb_m.group(1).replace(",", " ").split()]
        vb_w, vb_h = nums[2], nums[3]
    else:
        w_m = re.search(r'width="([\d.]+)"', attrs)
        h_m = re.search(r'height="([\d.]+)"', attrs)
        vb_w = float(w_m.group(1)) if w_m else 100.0
        vb_h = float(h_m.group(1)) if h_m else 100.0

    inner = raw_svg[m_open.end() : m_close.start()]

    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}{old_id}"
        inner = inner.replace(f'id="{old_id}"', f'id="{new_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{new_id})")
        inner = inner.replace(f'href="#{old_id}"', f'href="#{new_id}"')

    cls_names = set(re.findall(r"\.(cls-[\w-]+|st\d+)\b", inner))
    for cls in sorted(cls_names, key=len, reverse=True):
        new_cls = f"{prefix}{cls}"
        inner = re.sub(rf"\.{re.escape(cls)}\b", f".{new_cls}", inner)
        inner = re.sub(rf'class="([^"]*)\b{re.escape(cls)}\b([^"]*)"', rf'class="\1{new_cls}\2"', inner)

    return inner, vb_w, vb_h


def _header_icon(blue: str) -> str:
    return (
        '<g transform="translate(16,8.5) scale(0.9375)">'
        f'<line x1="3.8" y1="4.5" x2="12.2" y2="3.8" stroke="{blue}" stroke-width="1.4" stroke-linecap="round"/>'
        f'<line x1="3.8" y1="4.5" x2="7.5" y2="12.2" stroke="{blue}" stroke-width="1.4" stroke-linecap="round"/>'
        f'<line x1="12.2" y1="3.8" x2="7.5" y2="12.2" stroke="{blue}" stroke-width="1.4" stroke-linecap="round"/>'
        f'<circle cx="3.8" cy="4.5" r="2.1" fill="{blue}"/>'
        f'<circle cx="12.2" cy="3.8" r="2.1" fill="{blue}"/>'
        f'<circle cx="7.5" cy="12.2" r="2.1" fill="{blue}"/>'
        "</g>"
    )


def _embed_avatar(avatar: tuple[str, float, float] | None, x: float, y: float, size: float, code: str, purple: str) -> str:
    if avatar:
        inner, vb_w, vb_h = avatar
        w = size * (vb_w / vb_h)
        return (
            f'<svg x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{size:.1f}" '
            f'viewBox="0 0 {vb_w:g} {vb_h:g}">\n{inner}\n</svg>'
        )
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="10" fill="{purple}" opacity="0.16"/>'
        f'<text x="{x + size/2:.1f}" y="{y + size/2 + 5:.1f}" text-anchor="middle" '
        f'font-size="14" font-weight="700" fill="{purple}">{html.escape(code)}</text>'
    )


def render_half_bars(profile: dict, avatar: tuple[str, float, float] | None) -> str:
    width, height = 480, 126
    blue, muted, purple = "#2f81f7", "#7d8590", "#88619a"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(profile["code"])} personality">',
        "<style>",
        f"  text {{ font-family: {FONT_STACK}; }}",
        f"  .h2 {{ font-size: 14.5px; font-weight: 600; fill: {blue}; }}",
        f"  .meta {{ font-size: 11.5px; font-weight: 400; fill: {muted}; }}",
        f"  .label {{ font-size: 11.5px; font-weight: 500; fill: {muted}; }}",
        f"  .pct {{ font-family: {MONO_STACK}; font-size: 11.5px; font-weight: 600; }}",
        "</style>",
        _header_icon(blue),
        f'<text x="38" y="20.5" class="h2">{html.escape(profile["code"])} personality</text>',
        f'<text x="464" y="20.5" text-anchor="end" class="meta">'
        f'<tspan fill="{purple}" font-weight="600">{html.escape(profile["archetype"])}</tspan>'
        f' · {html.escape(profile["role"])}</text>',
        _embed_avatar(avatar, 16.0, 34.0, 82.0, profile["code"], purple),
    ]

    bar_x = 188.0
    bar_w = 236.0
    bar_h = 6.0
    start_y = 43.0
    pitch = 17.5

    for idx, trait in enumerate(profile["traits"][:5]):
        ty = start_y + idx * pitch
        by = ty - 6.5
        color = trait["color"]
        pct = float(trait["pct"])
        fill_w = bar_w * (pct / 100.0)

        parts.append(f'<text x="112" y="{ty:.1f}" class="label">{html.escape(trait["label"])}</text>')
        parts.append(
            f'<rect x="{bar_x:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{color}" opacity="0.20"/>'
        )
        parts.append(
            f'<rect x="{bar_x:.1f}" y="{by:.1f}" width="{fill_w:.2f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{color}"/>'
        )
        parts.append(
            f'<text x="464" y="{ty:.1f}" text-anchor="end" class="pct" fill="{color}">{int(round(pct))}%</text>'
        )

    parts.append("</svg>\n")
    return "\n".join(parts)


def render_half_gauges(profile: dict, avatar: tuple[str, float, float] | None) -> str:
    width, height = 480, 126
    blue, muted, purple = "#2f81f7", "#7d8590", "#88619a"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(profile["code"])} personality">',
        "<style>",
        f"  text {{ font-family: {FONT_STACK}; }}",
        f"  .h2 {{ font-size: 14.5px; font-weight: 600; fill: {blue}; }}",
        f"  .meta {{ font-size: 11.5px; font-weight: 400; fill: {muted}; }}",
        f"  .gauge-num {{ font-family: {MONO_STACK}; font-size: 11px; font-weight: 600; }}",
        f"  .trait-label {{ font-size: 10.2px; font-weight: 500; fill: {muted}; }}",
        "</style>",
        _header_icon(blue),
        f'<text x="38" y="20.5" class="h2">{html.escape(profile["code"])} personality</text>',
        f'<text x="464" y="20.5" text-anchor="end" class="meta">'
        f'<tspan fill="{purple}" font-weight="600">{html.escape(profile["archetype"])}</tspan>'
        f' · {html.escape(profile["role"])}</text>',
        _embed_avatar(avatar, 16.0, 34.0, 82.0, profile["code"], purple),
    ]

    r = 19.5
    circ = 2.0 * math.pi * r
    cy = 70.0
    centers_x = [138.0, 211.0, 284.0, 357.0, 430.0]

    for idx, trait in enumerate(profile["traits"][:5]):
        cx = centers_x[idx]
        pct = float(trait["pct"])
        color = trait["color"]
        arc = circ * (pct / 100.0)

        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" '
            f'stroke="{color}" stroke-width="4.0" opacity="0.20"/>'
        )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" '
            f'stroke="{color}" stroke-width="4.0" stroke-linecap="round" '
            f'stroke-dasharray="{arc:.2f} {circ:.2f}" '
            f'transform="rotate(-90 {cx:.1f} {cy:.1f})"/>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{cy + 4.0:.1f}" text-anchor="middle" '
            f'class="gauge-num" fill="{color}">{int(round(pct))}%</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="109" text-anchor="middle" class="trait-label">'
            f'{html.escape(trait["label"])}</text>'
        )

    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 16Personalities SVG card.")
    parser.add_argument("--style", choices=["bars", "gauges"], default="gauges")
    parser.add_argument("--output", default="profile-16personalities.svg")
    parser.add_argument("--avatar-svg", default=None, help="Path to a local static or animated avatar SVG")
    parser.add_argument("--avatar-from-svg", default=None, help="Reuse embedded avatar from an existing SVG offline")
    parser.add_argument("--no-avatar", action="store_true")
    args = parser.parse_args()

    avatar = None
    if not args.no_avatar:
        if args.avatar_svg:
            avatar = extract_inner_svg(Path(args.avatar_svg).read_text(encoding="utf-8"))
        elif args.avatar_from_svg:
            avatar = extract_avatar_from_existing(Path(args.avatar_from_svg))
        if avatar is None and DEFAULT_PROFILE.get("avatar_url"):
            avatar = extract_inner_svg(fetch_text(DEFAULT_PROFILE["avatar_url"]))

    if args.style == "gauges":
        svg = render_half_gauges(DEFAULT_PROFILE, avatar)
    else:
        svg = render_half_bars(DEFAULT_PROFILE, avatar)

    out = Path(args.output)
    out.write_text(svg, encoding="utf-8")
    print(f"Generated {out} [{args.style}] ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
