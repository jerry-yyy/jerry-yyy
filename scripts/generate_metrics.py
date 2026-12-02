#!/usr/bin/env python3
"""Generate lowlighter/metrics-inspired GitHub profile SVGs (metrics card + language bar) using only Python stdlib."""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    avatarUrl(size: 80)
    createdAt
    followers { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) {
      totalCount
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
    allRepos: repositories(ownerAffiliations: OWNER) {
      totalCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: UPDATED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        diskUsage
        stargazerCount
        forkCount
        licenseInfo { spdxId name }
        releases { totalCount }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""

# Official GitHub Primer Octicons (16x16 viewBox)
OCTICONS = {
    "clock": "M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Zm7-3.25v2.992l2.028.812a.75.75 0 0 1-.557 1.392l-2.5-1A.751.751 0 0 1 7 8.25v-3.5a.75.75 0 0 1 1.5 0Z",
    "people": "M2 5.5a3.5 3.5 0 1 1 5.898 2.549 5.508 5.508 0 0 1 3.034 4.084.75.75 0 1 1-1.482.235 4 4 0 0 0-7.9 0 .75.75 0 0 1-1.482-.236A5.507 5.507 0 0 1 3.102 8.05 3.493 3.493 0 0 1 2 5.5ZM11 4a3.001 3.001 0 0 1 2.22 5.018 5.01 5.01 0 0 1 2.56 3.012.749.749 0 0 1-.885.954.752.752 0 0 1-.549-.514 3.507 3.507 0 0 0-2.522-2.372.75.75 0 0 1-.574-.73v-.352a.75.75 0 0 1 .416-.672A1.5 1.5 0 0 0 11 5.5.75.75 0 0 1 11 4Zm-5.5-.5a2 2 0 1 0-.001 3.999A2 2 0 0 0 5.5 3.5Z",
    "repo-push": "M1 2.5A2.5 2.5 0 0 1 3.5 0h8.75a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0V1.5h-8a1 1 0 0 0-1 1v6.708A2.493 2.493 0 0 1 3.5 9h3.25a.75.75 0 0 1 0 1.5H3.5a1 1 0 0 0 0 2h5.75a.75.75 0 0 1 0 1.5H3.5A2.5 2.5 0 0 1 1 11.5Zm13.23 7.79h-.001l-1.224-1.224v6.184a.75.75 0 0 1-1.5 0V9.066L10.28 10.29a.75.75 0 0 1-1.06-1.061l2.505-2.504a.75.75 0 0 1 1.06 0L15.29 9.23a.751.751 0 0 1-.018 1.042.751.751 0 0 1-1.042.018Z",
    "repo": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
    "git-commit": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "database": "M1 3.5c0-.626.292-1.165.7-1.59.406-.422.956-.767 1.579-1.041C4.525.32 6.195 0 8 0c1.805 0 3.475.32 4.722.869.622.274 1.172.62 1.578 1.04.408.426.7.965.7 1.591v9c0 .626-.292 1.165-.7 1.59-.406.422-.956.767-1.579 1.041C11.476 15.68 9.806 16 8 16c-1.805 0-3.475-.32-4.721-.869-.623-.274-1.173-.62-1.579-1.04-.408-.426-.7-.965-.7-1.591Zm1.5 0c0 .133.058.318.282.551.227.237.591.483 1.101.707C4.898 5.205 6.353 5.5 8 5.5c1.646 0 3.101-.295 4.118-.742.508-.224.873-.471 1.1-.708.224-.232.282-.417.282-.55 0-.133-.058-.318-.282-.551-.227-.237-.591-.483-1.101-.707C11.102 1.795 9.647 1.5 8 1.5c-1.646 0-3.101.295-4.118.742-.508.224-.873.471-1.1.708-.224.232-.282.417-.282.55Zm0 4.5c0 .133.058.318.282.551.227.237.591.483 1.101.707C4.898 9.705 6.353 10 8 10c1.646 0 3.101-.295 4.118-.742.508-.224.873-.471 1.1-.708.224-.232.282-.417.282-.55V5.724c-.241.15-.503.286-.778.407C11.475 6.68 9.805 7 8 7c-1.805 0-3.475-.32-4.721-.869a6.15 6.15 0 0 1-.779-.407Zm0 2.225V12.5c0 .133.058.318.282.55.227.237.592.484 1.1.708 1.016.447 2.471.742 4.118.742 1.647 0 3.102-.295 4.117-.742.51-.224.874-.47 1.101-.707.224-.233.282-.418.282-.551v-2.275c-.241.15-.503.285-.778.406-1.247.549-2.917.869-4.722.869-1.805 0-3.475-.32-4.721-.869a6.327 6.327 0 0 1-.779-.406Z",
    "law": "M8.75.75V2h.985c.304 0 .603.08.867.231l1.29.736c.038.022.08.033.124.033h2.234a.75.75 0 0 1 0 1.5h-.427l2.111 4.692a.75.75 0 0 1-.154.838l-.53-.53.529.531-.001.002-.002.002-.006.006-.006.005-.01.01-.045.04c-.21.176-.441.327-.686.45C14.556 10.78 13.88 11 13 11a4.498 4.498 0 0 1-2.023-.454 3.544 3.544 0 0 1-.686-.45l-.045-.04-.016-.015-.006-.006-.004-.004v-.001a.75.75 0 0 1-.154-.838L12.178 4.5h-.162c-.305 0-.604-.079-.868-.231l-1.29-.736a.245.245 0 0 0-.124-.033H8.75V13h2.5a.75.75 0 0 1 0 1.5h-6.5a.75.75 0 0 1 0-1.5h2.5V3.5h-.984a.245.245 0 0 0-.124.033l-1.289.737c-.265.15-.564.23-.869.23h-.162l2.112 4.692a.75.75 0 0 1-.154.838l-.53-.53.529.531-.001.002-.002.002-.006.006-.016.015-.045.04c-.21.176-.441.327-.686.45C4.556 10.78 3.88 11 3 11a4.498 4.498 0 0 1-2.023-.454 3.544 3.544 0 0 1-.686-.45l-.045-.04-.016-.015-.006-.006-.004-.004v-.001a.75.75 0 0 1-.154-.838L2.178 4.5H1.75a.75.75 0 0 1 0-1.5h2.234a.249.249 0 0 0 .125-.033l1.288-.737c.265-.15.564-.23.869-.23h.984V.75a.75.75 0 0 1 1.5 0Zm2.945 8.477c.285.135.718.273 1.305.273s1.02-.138 1.305-.273L13 6.327Zm-10 0c.285.135.718.273 1.305.273s1.02-.138 1.305-.273L3 6.327Z",
    "star": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z",
    "repo-forked": "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z",
    "git-pull-request": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "issue-opened": "M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z",
    "code": "M4.72 3.22a.75.75 0 0 1 1.06 1.06L2.06 8l3.72 3.72a.75.75 0 1 1-1.06 1.06L.47 8.53a.75.75 0 0 1 0-1.06l4.25-4.25Zm6.56 0a.75.75 0 1 0-1.06 1.06L13.94 8l-3.72 3.72a.75.75 0 1 0 1.06 1.06l4.25-4.25a.75.75 0 0 0 0-1.06l-4.25-4.25Z",
}

LEVEL_COLORS = {
    "NONE": "rgba(125, 133, 144, 0.22)",
    "FIRST_QUARTILE": "#9be9a8",
    "SECOND_QUARTILE": "#40c463",
    "THIRD_QUARTILE": "#30a14e",
    "FOURTH_QUARTILE": "#216e39",
}


def resolve_token(explicit: str | None) -> str | None:
    if explicit:
        return explicit.strip()
    env_tok = os.environ.get("METRICS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if env_tok:
        return env_tok.strip()
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"], stderr=subprocess.DEVNULL, text=True, timeout=3
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return None


def http_json(url: str, token: str | None = None, payload: dict | None = None) -> dict[str, Any]:
    headers = {
        "User-Agent": "pussinbits-profile-metrics",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_avatar_data_uri(url: str) -> str | None:
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "pussinbits-profile-metrics"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            ctype = resp.headers.get("Content-Type", "image/png").split(";")[0].strip()
            raw = resp.read()
            b64 = base64.b64encode(raw).decode("ascii")
            return f"data:{ctype};base64,{b64}"
    except Exception:
        return None


def plural(n: int, singular: str, plural_form: str | None = None) -> str:
    word = singular if n == 1 else (plural_form or f"{singular}s")
    return f"{n:,} {word}"


def format_joined(created_iso: str) -> str:
    created = dt.datetime.fromisoformat(created_iso.replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    days = max(0, (now - created).days)
    years = days // 365
    if years >= 1:
        unit = "year" if years == 1 else "years"
        return f"Joined GitHub {years} {unit} ago"
    months = max(1, days // 30)
    unit = "month" if months == 1 else "months"
    return f"Joined GitHub {months} {unit} ago"


def format_disk_kb(kb: int) -> str:
    if kb >= 1024 * 1024:
        return f"{kb / (1024 * 1024):.2f} GB used"
    if kb >= 1024:
        return f"{kb / 1024:.1f} MB used"
    return f"{kb} KB used"


def compute_streaks(days: list[dict[str, Any]]) -> tuple[int, int]:
    """Return (current_streak, longest_streak) from chronological contributionDays."""
    longest = 0
    running = 0
    for d in days:
        if d.get("contributionCount", 0) > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0

    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx].get("contributionCount", 0) == 0:
        idx -= 1
    while idx >= 0 and days[idx].get("contributionCount", 0) > 0:
        current += 1
        idx -= 1
    return current, longest


def fetch_metrics_graphql(username: str, token: str) -> dict[str, Any]:
    res = http_json(
        GRAPHQL_ENDPOINT,
        token=token,
        payload={"query": GRAPHQL_QUERY, "variables": {"login": username}},
    )
    if "errors" in res:
        raise RuntimeError(f"GraphQL error: {res['errors']}")
    user = res["data"]["user"]
    if not user:
        raise RuntimeError(f"User not found: {username}")

    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    all_days = [day for w in weeks for day in w["contributionDays"]]
    recent_14 = [d.get("contributionLevel", "NONE") for d in all_days[-14:]]
    while len(recent_14) < 14:
        recent_14.insert(0, "NONE")

    current_streak, longest_streak = compute_streaks(all_days)
    total_contribs = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    avg_per_day = total_contribs / max(1, len(all_days))

    repo_nodes = user["repositories"]["nodes"] or []
    total_stars = sum(r.get("stargazerCount", 0) for r in repo_nodes)
    total_forks = sum(r.get("forkCount", 0) for r in repo_nodes)
    total_disk_kb = sum(r.get("diskUsage", 0) or 0 for r in repo_nodes)
    total_releases = sum((r.get("releases") or {}).get("totalCount", 0) for r in repo_nodes)

    licenses = Counter()
    lang_bytes: Counter[str] = Counter()
    lang_colors: dict[str, str] = {}
    for r in repo_nodes:
        lic = r.get("licenseInfo")
        if lic and lic.get("spdxId") and lic["spdxId"] != "NOASSERTION":
            licenses[lic["spdxId"]] += 1
        for edge in (r.get("languages") or {}).get("edges") or []:
            node = edge["node"]
            name = node["name"]
            lang_bytes[name] += edge.get("size", 0)
            if node.get("color"):
                lang_colors[name] = node["color"]

    top_license = licenses.most_common(1)[0][0] if licenses else None
    total_lang_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        {
            "name": name,
            "pct": (size / total_lang_bytes) * 100.0,
            "color": lang_colors.get(name, "#8b949e"),
        }
        for name, size in lang_bytes.most_common(6)
    ]

    return {
        "name": user.get("name") or user["login"],
        "login": user["login"],
        "avatar_data_uri": fetch_avatar_data_uri(user.get("avatarUrl", "")),
        "joined_text": format_joined(user["createdAt"]),
        "followers": user["followers"]["totalCount"],
        "contributed_repos": user["repositoriesContributedTo"]["totalCount"],
        "recent_14": recent_14,
        "repo_count": user["allRepos"]["totalCount"],
        "original_repos": user["repositories"]["totalCount"],
        "total_contributions": total_contribs,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "avg_per_day": avg_per_day,
        "disk_kb": total_disk_kb,
        "top_license": top_license,
        "stars": total_stars,
        "forks": total_forks,
        "pull_requests": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "releases": total_releases,
        "lang_count": len(lang_bytes),
        "top_langs": top_langs,
    }


def icon_svg(name: str, x: float, y: float, fill: str, size: float = 14.0) -> str:
    scale = size / 16.0
    path = OCTICONS[name]
    return (
        f'<g transform="translate({x:.1f},{y:.1f}) scale({scale:.4f})">'
        f'<path fill="{fill}" fill-rule="evenodd" d="{path}"/></g>'
    )


def render_metrics_svg(data: dict[str, Any]) -> str:
    """Compact 480x208 profile header + repositories card (aligned with half-width Lego calendar)."""
    width = 480
    height = 208
    blue = "#2f81f7"
    muted = "#7d8590"

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(data["name"])} GitHub Metrics">',
        "<defs>",
        '  <clipPath id="avatar-clip"><circle cx="27" cy="23" r="11"/></clipPath>',
        "</defs>",
        "<style>",
        '  text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }',
        f"  .h1 {{ font-size: 16px; font-weight: 600; fill: {blue}; }}",
        f"  .h2 {{ font-size: 14.5px; font-weight: 600; fill: {blue}; }}",
        f"  .field {{ font-size: 12.5px; font-weight: 400; fill: {muted}; }}",
        "</style>",
    ]

    # Section 1: Header (Avatar + Name)
    if data.get("avatar_data_uri"):
        parts.append(
            f'<image x="16" y="12" width="22" height="22" '
            f'href="{data["avatar_data_uri"]}" clip-path="url(#avatar-clip)" '
            f'preserveAspectRatio="xMidYMid slice"/>'
        )
    else:
        initials = html.escape(data["name"][:2].upper())
        parts.append(
            f'<circle cx="27" cy="23" r="11" fill="{blue}"/>'
            f'<text x="27" y="26.5" text-anchor="middle" font-size="9" '
            f'font-weight="700" fill="#ffffff">{initials}</text>'
        )
    parts.append(f'<text x="45" y="28.5" class="h1">{html.escape(data["name"])}</text>')

    # Row 1: Joined GitHub | 14-day green contribution strip
    parts.append(icon_svg("clock", 16, 40.5, muted))
    parts.append(f'<text x="38" y="51.5" class="field">{html.escape(data["joined_text"])}</text>')

    sq_x = 252
    for level in data["recent_14"][:14]:
        fill = LEVEL_COLORS.get(level, LEVEL_COLORS["NONE"])
        parts.append(f'<rect x="{sq_x}" y="42" width="10" height="10" rx="2" fill="{fill}"/>')
        sq_x += 13

    # Row 2: Followers | Contributed to N repositories
    followers_txt = f"Followed by {plural(data['followers'], 'user')}"
    contrib_repos_txt = f"Contributed to {plural(data['contributed_repos'], 'repository', 'repositories')}"
    parts.append(icon_svg("people", 16, 62.5, muted))
    parts.append(f'<text x="38" y="73.5" class="field">{html.escape(followers_txt)}</text>')
    parts.append(icon_svg("repo-push", 252, 62.5, muted))
    parts.append(f'<text x="274" y="73.5" class="field">{html.escape(contrib_repos_txt)}</text>')

    # Section 2: Repositories (4 clean non-duplicated rows)
    repo_header = plural(data["repo_count"], "Repository", "Repositories")
    parts.append(icon_svg("repo", 16, 92.5, blue, size=15.0))
    parts.append(f'<text x="38" y="104.5" class="h2">{html.escape(repo_header)}</text>')

    license_txt = (
        f"Prefer {data['top_license']} license"
        if data.get("top_license")
        else f"{plural(data['original_repos'], 'original repo')}"
    )

    left_rows = [
        ("git-commit", f"{data['total_contributions']:,} Contributions (1y)"),
        ("database", format_disk_kb(data["disk_kb"])),
        ("law", license_txt),
        ("code", plural(data["lang_count"], "Language") + " used"),
    ]
    right_rows = [
        ("star", plural(data["stars"], "Stargazer")),
        ("repo-forked", plural(data["forks"], "Fork")),
        ("git-pull-request", plural(data["pull_requests"], "Pull request")),
        ("issue-opened", plural(data["issues"], "Issue")),
    ]

    base_y = 127.0
    step_y = 22.5
    for idx in range(len(left_rows)):
        ty = base_y + idx * step_y
        iy = ty - 11.0
        l_icon, l_text = left_rows[idx]
        r_icon, r_text = right_rows[idx]
        parts.append(icon_svg(l_icon, 16, iy, muted))
        parts.append(f'<text x="38" y="{ty:.1f}" class="field">{html.escape(l_text)}</text>')
        parts.append(icon_svg(r_icon, 252, iy, muted))
        parts.append(f'<text x="274" y="{ty:.1f}" class="field">{html.escape(r_text)}</text>')

    parts.append("</svg>\n")
    return "\n".join(parts)


def _est_lang_cell_width(name: str, pct_str: str) -> float:
    """Estimate pixel width of '<dot> <name> <pct>' at 11.5px system sans-serif."""
    w = 13.0  # 8px dot + 5px gap
    for ch in f"{name} {pct_str}":
        if ch in "ilIjtf r1.,":
            w += 4.2
        elif ch in "WMmw%":
            w += 10.0
        elif ch.isupper() or ch.isdigit():
            w += 7.6
        else:
            w += 6.6
    return w


def render_languages_svg(data: dict[str, Any]) -> str:
    """Compact half-width 480x104 Most used languages card with collision-free dynamic columns."""
    width = 480
    height = 104
    blue = "#2f81f7"
    muted = "#7d8590"
    langs = data.get("top_langs") or []

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Most used languages">',
        "<defs>",
        '  <clipPath id="lang-bar-clip"><rect x="16" y="31" width="448" height="8" rx="4"/></clipPath>',
        "</defs>",
        "<style>",
        '  text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }',
        f"  .h2 {{ font-size: 14.5px; font-weight: 600; fill: {blue}; }}",
        f"  .lang-name {{ font-size: 11.5px; font-weight: 400; fill: {muted}; }}",
        f"  .lang-pct {{ font-size: 11px; font-weight: 400; fill: {muted}; opacity: 0.78; }}",
        "</style>",
        icon_svg("code", 16, 8.5, blue, size=15.0),
        '<text x="38" y="20.5" class="h2">Most used languages</text>',
        '<g clip-path="url(#lang-bar-clip)">',
        '<rect x="16" y="31" width="448" height="8" fill="rgba(125,133,144,0.2)"/>',
    ]

    bar_x = 16.0
    bar_w = 448.0
    if langs:
        total_pct = sum(l["pct"] for l in langs) or 100.0
        cur_x = bar_x
        for i, lang in enumerate(langs):
            seg_w = (lang["pct"] / total_pct) * bar_w
            if i == len(langs) - 1:
                seg_w = max(0.0, bar_x + bar_w - cur_x)
            parts.append(
                f'<rect x="{cur_x:.2f}" y="31" width="{seg_w:.2f}" height="8" '
                f'fill="{html.escape(lang["color"], quote=True)}"/>'
            )
            cur_x += seg_w
    parts.append("</g>")

    # Dynamically compute 3 column x-positions so long names (e.g. Jupyter Notebook) never overlap
    shown = [
        {"name": l["name"], "pct_str": f"{l['pct']:.1f}%", "color": l["color"]}
        for l in langs[:6]
    ]
    n_cols = min(3, len(shown))
    if n_cols > 0:
        min_gap = 14.0
        max_total = bar_w - min_gap * max(0, n_cols - 1)

        def calc_col_widths() -> list[float]:
            widths = [0.0] * n_cols
            for idx, item in enumerate(shown):
                c = idx % n_cols
                widths[c] = max(widths[c], _est_lang_cell_width(item["name"], item["pct_str"]))
            return widths

        col_w = calc_col_widths()
        # Gracefully trim only if 3 ultra-long names ever exceed usable width
        while sum(col_w) > max_total:
            widest_c = max(range(n_cols), key=lambda c: col_w[c])
            trimmed = False
            for idx, item in enumerate(shown):
                if idx % n_cols == widest_c and len(item["name"]) > 8:
                    base = item["name"].rstrip("…")
                    item["name"] = base[:-1].rstrip() + "…"
                    trimmed = True
            if not trimmed:
                break
            col_w = calc_col_widths()

        gap = (bar_w - sum(col_w)) / max(1, n_cols - 1) if n_cols > 1 else 0.0
        col_xs = [bar_x]
        for c in range(1, n_cols):
            col_xs.append(col_xs[-1] + col_w[c - 1] + gap)

        row_ys = [58, 78]
        for idx, item in enumerate(shown):
            cx = col_xs[idx % n_cols]
            ry = row_ys[idx // n_cols]
            parts.append(
                f'<circle cx="{cx + 4:.1f}" cy="{ry - 3.5:.1f}" r="4" '
                f'fill="{html.escape(item["color"], quote=True)}"/>'
            )
            parts.append(
                f'<text x="{cx + 13:.1f}" y="{ry}" class="lang-name">'
                f'{html.escape(item["name"])} '
                f'<tspan class="lang-pct">{item["pct_str"]}</tspan></text>'
            )

    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate custom GitHub profile metrics SVGs.")
    parser.add_argument("--username", default=os.environ.get("GITHUB_USERNAME", "pussinbits"))
    parser.add_argument("--output", default="profile-metrics.svg")
    parser.add_argument("--languages-output", default="profile-languages.svg")
    parser.add_argument("--stats-json", default="profile-3d-contrib/metrics.json")
    parser.add_argument("--from-json", default=None, help="Render from an existing full metrics JSON file")
    parser.add_argument("--token", default=None)
    args = parser.parse_args()

    if args.from_json:
        data = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    else:
        token = resolve_token(args.token)
        if not token:
            print("Error: GITHUB_TOKEN or METRICS_TOKEN is required.", file=sys.stderr)
            return 1
        data = fetch_metrics_graphql(args.username, token)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_svg = render_metrics_svg(data)
    out_path.write_text(metrics_svg, encoding="utf-8")

    lang_path = Path(args.languages_output)
    lang_path.parent.mkdir(parents=True, exist_ok=True)
    lang_svg = render_languages_svg(data)
    lang_path.write_text(lang_svg, encoding="utf-8")

    stats_path = Path(args.stats_json)
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    stats_summary = {
        "total_contributions": data["total_contributions"],
        "current_streak": data["current_streak"],
        "longest_streak": data["longest_streak"],
        "avg_per_day": round(float(data["avg_per_day"]), 2),
    }
    stats_path.write_text(json.dumps(stats_summary, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {out_path}, {lang_path}, and {stats_path} for {data['login']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
