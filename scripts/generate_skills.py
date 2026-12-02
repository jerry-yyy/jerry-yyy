#!/usr/bin/env python3
"""Generate profile-skills.svg with a matching blue Tech stack header and embedded skillicons."""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import urllib.request
from pathlib import Path

DEFAULT_ICONS = "py,r,swift,c,pytorch,sklearn,mysql,html,css,js,git,linux,docker,latex"


def fetch_skillicons_svg(icons: str, perline: int, theme: str) -> str:
    url = f"https://skillicons.dev/icons?i={icons}&perline={perline}&theme={theme}"
    req = urllib.request.Request(url, headers={"User-Agent": "pussinbits-profile-skills"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8")
    except Exception:
        return subprocess.check_output(["curl", "-fsSL", url], text=True, timeout=20)


def extract_inner_svg(raw_svg: str) -> tuple[str, float, float]:
    """Return (inner_markup, viewbox_width, viewbox_height) with namespaced IDs."""
    m_open = re.search(r"<svg\b([^>]*)>", raw_svg, flags=re.DOTALL)
    m_close = re.search(r"</svg>\s*$", raw_svg)
    if not m_open or not m_close:
        raise ValueError("Unexpected SVG structure from skillicons.dev")

    attrs = m_open.group(1)
    vb_m = re.search(r'viewBox="([^"]+)"', attrs)
    if vb_m:
        parts = [float(x) for x in vb_m.group(1).replace(",", " ").split()]
        vb_w, vb_h = parts[2], parts[3]
    else:
        w_m = re.search(r'width="([\d.]+)"', attrs)
        h_m = re.search(r'height="([\d.]+)"', attrs)
        vb_w = float(w_m.group(1)) if w_m else 448.0
        vb_h = float(h_m.group(1)) if h_m else 121.0

    inner = raw_svg[m_open.end() : m_close.start()]

    # Namespace all ids and url(#...) / href="#..." references to avoid collisions
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"si_{old_id}"
        inner = inner.replace(f'id="{old_id}"', f'id="{new_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{new_id})")
        inner = inner.replace(f'href="#{old_id}"', f'href="#{new_id}"')

    return inner, vb_w, vb_h


def render_skills_svg(raw_skillicons: str, title: str) -> str:
    inner, vb_w, vb_h = extract_inner_svg(raw_skillicons)

    card_w = 480
    pad_x = 16
    icons_w = card_w - pad_x * 2  # 448, matches profile-metrics.svg bar width
    icons_h = icons_w * (vb_h / vb_w)
    icons_y = 32
    card_h = round(icons_y + icons_h + 10)

    blue = "#2f81f7"
    escaped_title = html.escape(title)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{card_w}" height="{card_h}" '
        f'viewBox="0 0 {card_w} {card_h}" role="img" aria-label="{escaped_title}">\n'
        "<style>\n"
        '  .h2 { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; '
        f"font-size: 14.5px; font-weight: 600; fill: {blue}; }}\n"
        "</style>\n"
        f'<g transform="translate({pad_x},8.5) scale(0.9375)" fill="none" stroke="{blue}" '
        'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">\n'
        '  <polygon points="8,1.75 14.25,5 8,8.25 1.75,5"/>\n'
        '  <polyline points="1.75,8.25 8,11.5 14.25,8.25"/>\n'
        '  <polyline points="1.75,11.25 8,14.5 14.25,11.25"/>\n'
        "</g>\n"
        f'<text x="38" y="20.5" class="h2">{escaped_title}</text>\n'
        f'<svg x="{pad_x}" y="{icons_y}" width="{icons_w}" height="{icons_h:.2f}" '
        f'viewBox="0 0 {vb_w:g} {vb_h:g}">\n'
        f"{inner}\n"
        "</svg>\n"
        "</svg>\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate profile-skills.svg")
    parser.add_argument("--icons", default=DEFAULT_ICONS)
    parser.add_argument("--perline", type=int, default=7)
    parser.add_argument("--theme", default="dark")
    parser.add_argument("--title", default="Tech stack")
    parser.add_argument("--output", default="profile-skills.svg")
    args = parser.parse_args()

    raw = fetch_skillicons_svg(args.icons, args.perline, args.theme)
    svg = render_skills_svg(raw, args.title)
    out = Path(args.output)
    out.write_text(svg, encoding="utf-8")
    print(f"Generated {out} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
