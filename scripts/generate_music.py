#!/usr/bin/env python3
"""Generate a lowlighter/metrics-style Apple Music Suggested tracks SVG using only Python stdlib."""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import random
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_ALBUMS = [
    "https://music.apple.com/us/album/rachmaninov-piano-concertos-nos-2-3/1452367976",
]

PLAY_OCTICON_PATH = (
    "M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 "
    "6.5 6.5 0 0 0-13 0Zm4.879-2.773 4.264 2.559a.25.25 0 0 1 0 .428"
    "l-4.264 2.559A.25.25 0 0 1 6 10.559V5.442a.25.25 0 0 1 .379-.215Z"
)


def fetch_bytes(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "pussinbits-profile-music"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            ctype = resp.headers.get("Content-Type", "application/octet-stream").split(";")[0].strip()
            return resp.read(), ctype
    except Exception:
        raw = subprocess.check_output(["curl", "-fsSL", url], timeout=20)
        ctype = "image/jpeg" if url.lower().endswith((".jpg", ".jpeg")) else "application/json"
        return raw, ctype


def parse_apple_music_album_url(url: str) -> tuple[str, str]:
    m = re.search(r"music\.apple\.com/([a-z]{2})/album/[^/]+/(\d+)", url)
    if m:
        return m.group(1), m.group(2)
    m2 = re.search(r"/(\d+)(?:\?|$)", url)
    if m2:
        return "us", m2.group(1)
    raise ValueError(f"Could not extract Apple Music album ID from URL: {url}")


def fetch_album_tracks(album_url: str) -> list[dict[str, Any]]:
    country, album_id = parse_apple_music_album_url(album_url)
    lookup_url = f"https://itunes.apple.com/lookup?id={album_id}&entity=song&country={country}"
    raw, _ = fetch_bytes(lookup_url)
    payload = json.loads(raw.decode("utf-8"))

    tracks = []
    for item in payload.get("results", []):
        if item.get("wrapperType") != "track":
            continue
        art_url = item.get("artworkUrl100", "")
        if art_url:
            art_url = re.sub(r"\d+x\d+bb", "200x200bb", art_url)
        tracks.append(
            {
                "title": item.get("trackName", "Unknown Track"),
                "artist": item.get("artistName", "Unknown Artist"),
                "album": item.get("collectionName", ""),
                "artwork_url": art_url,
            }
        )
    return tracks


def truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def render_music_svg(
    tracks: list[dict[str, Any]],
    title: str = "Suggested tracks",
    subtitle: str = "From Apple Music",
) -> str:
    width = 480
    height = 163
    blue = "#2f81f7"
    muted = "#7d8590"

    # Cache base64 artwork by URL
    art_cache: dict[str, str | None] = {}
    for t in tracks:
        u = t.get("artwork_url", "")
        if u and u not in art_cache:
            try:
                raw, ctype = fetch_bytes(u)
                if not ctype.startswith("image/"):
                    ctype = "image/jpeg"
                art_cache[u] = f"data:{ctype};base64,{base64.b64encode(raw).decode('ascii')}"
            except Exception:
                art_cache[u] = None

    row_ys = [54, 108]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        "<defs>",
    ]
    for idx, y in enumerate(row_ys[: len(tracks)]):
        parts.append(f'  <clipPath id="cover-{idx}"><rect x="16" y="{y}" width="42" height="42" rx="6"/></clipPath>')
    parts.extend(
        [
            "</defs>",
            "<style>",
            '  text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }',
            f"  .h2 {{ font-size: 14.5px; font-weight: 600; fill: {blue}; }}",
            f"  .sub {{ font-size: 12px; font-weight: 400; fill: {muted}; }}",
            f"  .track {{ font-size: 12.5px; font-weight: 600; fill: {muted}; }}",
            f"  .artist {{ font-size: 11.5px; font-weight: 400; fill: {muted}; opacity: 0.82; }}",
            "</style>",
            # Header: [play] Suggested tracks (aligned identically to profile-skills.svg)
            f'<g transform="translate(16,8.5) scale(0.9375)">'
            f'<path fill="{blue}" fill-rule="evenodd" d="{PLAY_OCTICON_PATH}"/></g>',
            f'<text x="38" y="20.5" class="h2">{html.escape(title)}</text>',
            # Subtitle: [music note] From Apple Music
            '<g transform="translate(16,30.5) scale(0.82)">'
            f'<path d="M6 12V3.5L13.5 2v8.5" fill="none" stroke="{muted}" stroke-width="1.5" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="4.2" cy="12.2" r="2.1" fill="{muted}"/>'
            f'<circle cx="11.7" cy="10.7" r="2.1" fill="{muted}"/>'
            "</g>",
            f'<text x="35" y="41.5" class="sub">{html.escape(subtitle)}</text>',
        ]
    )

    for idx, track in enumerate(tracks[:2]):
        y = row_ys[idx]
        data_uri = art_cache.get(track.get("artwork_url", ""))
        if data_uri:
            parts.append(
                f'<image x="16" y="{y}" width="42" height="42" href="{data_uri}" '
                f'clip-path="url(#cover-{idx})" preserveAspectRatio="xMidYMid slice"/>'
            )
        else:
            parts.append(f'<rect x="16" y="{y}" width="42" height="42" rx="6" fill="rgba(125,133,144,0.2)"/>')
        parts.append(
            f'<rect x="16" y="{y}" width="42" height="42" rx="6" fill="none" '
            'stroke="rgba(125,133,144,0.28)" stroke-width="1"/>'
        )
        t_name = html.escape(truncate(track["title"], 54))
        a_name = html.escape(truncate(track["artist"], 58))
        parts.append(f'<text x="68" y="{y + 17}" class="track">{t_name}</text>')
        parts.append(f'<text x="68" y="{y + 34}" class="artist">{a_name}</text>')

    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Apple Music Suggested tracks SVG.")
    parser.add_argument("--url", action="append", help="Apple Music album URL (repeatable)")
    parser.add_argument("--limit", type=int, default=2)
    parser.add_argument("--title", default="Suggested tracks")
    parser.add_argument("--subtitle", default="From Apple Music")
    parser.add_argument("--output", default="profile-music.svg")
    parser.add_argument("--seed", default=None, help="Optional RNG seed (defaults to UTC YYYY-MM-DD)")
    args = parser.parse_args()

    urls = args.url or DEFAULT_ALBUMS
    all_tracks: list[dict[str, Any]] = []
    for u in urls:
        all_tracks.extend(fetch_album_tracks(u))

    if not all_tracks:
        print("Error: No tracks found for provided Apple Music URL(s).", file=sys.stderr)
        return 1

    seed = args.seed or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    rng = random.Random(seed)
    chosen = rng.sample(all_tracks, k=min(args.limit, len(all_tracks)))

    svg = render_music_svg(chosen, title=args.title, subtitle=args.subtitle)
    out = Path(args.output)
    out.write_text(svg, encoding="utf-8")
    summary = ", ".join(t["title"] for t in chosen)
    print(f"Generated {out} ({len(svg)} bytes): {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
