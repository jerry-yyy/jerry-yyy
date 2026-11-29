#!/usr/bin/env python3
"""Compose individual modular SVGs into two tight, equal-height column SVGs (left + right light/dark)."""

from __future__ import annotations

import re
from pathlib import Path

COL_WIDTH = 480
COL_HEIGHT = 490


def _scope_css(css_text: str, scope_id: str) -> str:
    """Prefix every CSS rule selector with #<scope_id> so styles never leak across nested SVGs."""
    def repl_rule(m: re.Match) -> str:
        selectors_raw = m.group(1).strip()
        body = m.group(2)
        if not selectors_raw or selectors_raw.startswith("@"):
            return m.group(0)
        scoped = ", ".join(f"#{scope_id} {sel.strip()}" for sel in selectors_raw.split(",") if sel.strip())
        return f"{scoped} {{{body}}}"

    return re.sub(r"([^{}@]+)\{([^{}]*)\}", repl_rule, css_text)


def _embed_svg(path: Path, x: float, y: float, width: float, height: float, prefix: str) -> str:
    raw = path.read_text(encoding="utf-8")
    m_open = re.search(r"<svg\b([^>]*)>", raw, flags=re.DOTALL)
    m_close = re.search(r"</svg>\s*$", raw)
    if not m_open or not m_close:
        raise ValueError(f"Invalid SVG file: {path}")

    attrs = m_open.group(1)
    vb_m = re.search(r'viewBox="([^"]+)"', attrs)
    if vb_m:
        vb = vb_m.group(1)
    else:
        w_m = re.search(r'width="([\d.]+)"', attrs)
        h_m = re.search(r'height="([\d.]+)"', attrs)
        vb = f"0 0 {w_m.group(1) if w_m else width} {h_m.group(1) if h_m else height}"

    inner = raw[m_open.end() : m_close.start()]
    scope_id = f"wrap_{prefix}"

    # Namespace all element IDs and internal references (url(#...) / href="#...")
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}{old_id}"
        inner = inner.replace(f'id="{old_id}"', f'id="{new_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{new_id})")
        inner = inner.replace(f'href="#{old_id}"', f'href="#{new_id}"')

    # Scope every <style> block to #<scope_id>
    inner = re.sub(
        r"(<style[^>]*>)(.*?)(</style>)",
        lambda m: m.group(1) + _scope_css(m.group(2), scope_id) + m.group(3),
        inner,
        flags=re.DOTALL,
    )

    return (
        f'<svg id="{scope_id}" x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" '
        f'viewBox="{vb}">\n{inner}\n</svg>'
    )


def compose_column(slots: list[tuple[Path, float, float, float, float, str]], out_path: Path, aria_label: str) -> None:
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{COL_WIDTH}" height="{COL_HEIGHT}" '
        f'viewBox="0 0 {COL_WIDTH} {COL_HEIGHT}" role="img" aria-label="{aria_label}">'
    ]
    for path, x, y, w, h, prefix in slots:
        parts.append(_embed_svg(path, x, y, w, h, prefix))
    parts.append("</svg>\n")
    out_path.write_text("\n".join(parts), encoding="utf-8")
    print(f"Composed {out_path} ({out_path.stat().st_size} bytes)")


def main() -> int:
    root = Path(".")

    # Left column: Profile + Repos (y=0) -> Most used languages (y=214) -> Tech stack (y=322)
    compose_column(
        [
            (root / "profile-metrics.svg", 0, 0, 480, 208, "lm_"),
            (root / "profile-languages.svg", 0, 214, 480, 104, "ll_"),
            (root / "profile-skills.svg", 0, 322, 480, 163, "ls_"),
        ],
        root / "profile-left.svg",
        "GitHub Metrics, Languages and Tech Stack",
    )

    # Right column (Light): INTP-A gauges (y=8) -> Lego calendar light (y=134) -> Suggested tracks (y=322)
    compose_column(
        [
            (root / "profile-16personalities.svg", 0, 8, 480, 126, "rp_"),
            (root / "profile-3d-contrib/profile-gitblock.svg", 0, 134, 480, 208, "rc_"),
            (root / "profile-music.svg", 0, 322, 480, 163, "rm_"),
        ],
        root / "profile-right.svg",
        "INTP-A Personality, Contributions Calendar and Suggested Tracks (Light)",
    )

    # Right column (Dark): INTP-A gauges (y=8) -> Lego calendar dark (y=134) -> Suggested tracks (y=322)
    compose_column(
        [
            (root / "profile-16personalities.svg", 0, 8, 480, 126, "rp_"),
            (root / "profile-3d-contrib/profile-gitblock-dark.svg", 0, 134, 480, 208, "rc_"),
            (root / "profile-music.svg", 0, 322, 480, 163, "rm_"),
        ],
        root / "profile-right-dark.svg",
        "INTP-A Personality, Contributions Calendar and Suggested Tracks (Dark)",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
