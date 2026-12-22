#!/usr/bin/env python3
"""Generate a self-hosted GitHub profile card SVG using the GitHub GraphQL API."""

import base64
import html
import json
import os
import textwrap
import urllib.request
from datetime import datetime, timezone

GRAPHQL_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    bio
    avatarUrl(size: 256)
    contributionsCollection {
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
    repositories(
      first: 100
      ownerAffiliations: OWNER
      isFork: false
      orderBy: {field: PUSHED_AT, direction: DESC}
    ) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

LEVEL_COLORS = {
    "NONE": ("#111827", "0.08"),
    "FIRST_QUARTILE": ("#6098f7", "1"),
    "SECOND_QUARTILE": ("#387bef", "1"),
    "THIRD_QUARTILE": ("#2e63d5", "1"),
    "FOURTH_QUARTILE": ("#1e40af", "1"),
}

MONTH_NAMES = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

# Separated rows for Languages, Tech Stack, Hardware, and Contact (clickable <a href>)
CHIP_ROWS = [
    {
        "title": "LANGUAGES",
        "y": 552,
        "items": [
            {
                "name": "C",
                "bg": "#1e3a8a",
                "fg": "#f8fafc",
                "icon": '<path fill="#93c5fd" d="M12 2L3.34 7v10L12 22l8.66-5V7L12 2zm0 4.2a5.8 5.8 0 0 1 4.95 2.78l-2.48 1.43a2.95 2.95 0 1 0 0 3.18l2.48 1.43A5.8 5.8 0 1 1 12 6.2z"/>',
            },
            {
                "name": "Python",
                "bg": "#1e40af",
                "fg": "#f8fafc",
                "icon": '<path fill="#fde047" d="M11.9 2c-3.1 0-2.9 1.35-2.9 1.35V5.8h3v.7H7.8S5 6.2 5 9.8s2.45 3.45 2.45 3.45h1.45v-1.7s-.08-2.45 2.4-2.45h3.9s2.2.04 2.2-2.12V4.35S17.75 2 11.9 2zm-1.65 1.35a.65.65 0 1 1 0 1.3.65.65 0 0 1 0-1.3z"/><path fill="#93c5fd" d="M12.1 22c3.1 0 2.9-1.35 2.9-1.35V18.2h-3v-.7h4.2S19 17.8 19 14.2s-2.45-3.45-2.45-3.45H15.1v1.7s.08 2.45-2.4 2.45H8.8s-2.2-.04-2.2 2.12v2.63S6.25 22 12.1 22zm1.65-1.35a.65.65 0 1 1 0-1.3.65.65 0 0 1 0 1.3z"/>',
            },
            {
                "name": "TypeScript",
                "bg": "#1d4ed8",
                "fg": "#f8fafc",
                "icon": '<rect x="2" y="2" width="20" height="20" rx="3" fill="#3b82f6"/><text x="12" y="17" text-anchor="middle" font-size="11" font-weight="700" fill="#ffffff">TS</text>',
            },
            {
                "name": "JavaScript",
                "bg": "#854d0e",
                "fg": "#fef9c3",
                "icon": '<rect x="2" y="2" width="20" height="20" rx="3" fill="#facc15"/><text x="12" y="17" text-anchor="middle" font-size="11" font-weight="700" fill="#111827">JS</text>',
            },
            {
                "name": "Verilog",
                "bg": "#1e293b",
                "fg": "#f8fafc",
                "icon": '<path fill="#93c5fd" d="M4 5h4.5L12 15.5 15.5 5H20l-6 14h-4L4 5z"/>',
            },
        ],
    },
    {
        "title": "TECH STACK",
        "y": 604,
        "items": [
            {
                "name": "OpenCV",
                "bg": "#0f172a",
                "fg": "#f8fafc",
                "icon": '<circle cx="12" cy="6.5" r="3.6" fill="none" stroke="#ef4444" stroke-width="2.4"/><circle cx="7.2" cy="15.5" r="3.6" fill="none" stroke="#22c55e" stroke-width="2.4"/><circle cx="16.8" cy="15.5" r="3.6" fill="none" stroke="#3b82f6" stroke-width="2.4"/>',
            },
            {
                "name": "Vivado",
                "bg": "#312e81",
                "fg": "#eef2ff",
                "icon": '<path fill="#a5b4fc" d="M4 4h7v7H4V4zm9 0h7v7h-7V4zM4 13h7v7H4v-7zm9 3.5L16.5 13 20 16.5 16.5 20 13 16.5z"/>',
            },
            {
                "name": "PWA",
                "bg": "#4c1d95",
                "fg": "#f5f3ff",
                "icon": '<path fill="#c4b5fd" d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/>',
            },
            {
                "name": "OpenStreetMap",
                "bg": "#064e3b",
                "fg": "#ecfdf5",
                "icon": '<path fill="#6ee7b7" d="M12 2a7 7 0 0 0-7 7c0 5.25 7 13 7 13s7-7.75 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/>',
            },
        ],
    },
    {
        "title": "HARDWARE",
        "y": 656,
        "items": [
            {
                "name": "FPGA (Nexys A7)",
                "bg": "#334155",
                "fg": "#f8fafc",
                "icon": '<path fill="#38bdf8" d="M7 2v2H5v2H3v2h2v2H3v2h2v2H3v2h2v2h2v2h2v-2h2v2h2v-2h2v2h2v-2h2v-2h2v-2h-2v-2h2v-2h-2V8h2V6h-2V4h-2V2h-2v2h-2V2h-2v2H9V2H7zm2 6h6v8H9V8z"/>',
            },
            {
                "name": "ESP32",
                "bg": "#7f1d1d",
                "fg": "#fef2f2",
                "icon": '<path fill="#fca5a5" d="M12 4a9.5 9.5 0 0 0-9.5 9.5h2.2a7.3 7.3 0 0 1 14.6 0h2.2A9.5 9.5 0 0 0 12 4zm0 4.2a5.3 5.3 0 0 0-5.3 5.3h2.2a3.1 3.1 0 0 1 6.2 0h2.2A5.3 5.3 0 0 0 12 8.2zm0 4.1a1.6 1.6 0 1 0 0 3.2 1.6 1.6 0 0 0 0-3.2z"/>',
            },
            {
                "name": "LiDAR",
                "bg": "#134e4a",
                "fg": "#f0fdfa",
                "icon": '<circle cx="12" cy="12" r="2.2" fill="#5eead4"/><circle cx="12" cy="12" r="5.5" fill="none" stroke="#5eead4" stroke-width="1.6" stroke-dasharray="3 2"/><circle cx="12" cy="12" r="9" fill="none" stroke="#2dd4bf" stroke-width="1.4" stroke-dasharray="4 3"/>',
            },
            {
                "name": "Dobot MG400",
                "bg": "#3f3f46",
                "fg": "#fafafa",
                "icon": '<path fill="#fbbf24" d="M4 19h16v2H4v-2zm3-2v-3l4-4-2.5-3.5L13 3l3.5 3.5-2.2 2.2 2.2 2.3-1.4 1.4-2.2-2.2-2.9 2.9V17H7z"/>',
            },
        ],
    },
    {
        "title": "CONTACT",
        "y": 708,
        "items": [
            {
                "name": "github.com/newton1306",
                "href": "https://github.com/newton1306",
                "bg": "#111827",
                "fg": "#f9fafb",
                "icon": '<path fill="#f9fafb" d="M12 2A10 10 0 0 0 8.84 21.5c.5.08.66-.23.66-.5v-1.69c-2.67.6-3.22-1.29-3.22-1.29-.44-1.11-1.07-1.4-1.07-1.4-.87-.6.07-.59.07-.59.96.07 1.47 1 1.47 1 .86 1.47 2.26 1.05 2.81.8.09-.62.34-1.05.61-1.29-2.13-.25-4.38-1.08-4.38-4.77 0-1.05.37-1.91 1-2.58-.1-.25-.44-1.24.1-2.58 0 0 .82-.26 2.68.98a9.2 9.2 0 0 1 4.88 0c1.86-1.24 2.68-.98 2.68-.98.54 1.34.2 2.33.1 2.58.63.67 1 1.53 1 2.58 0 3.7-2.25 4.52-4.39 4.76.35.3.66.89.66 1.8v2.67c0 .27.16.58.67.49A10 10 0 0 0 12 2z"/>',
            },
            {
                "name": "LinkedIn (dummy)",
                "href": "https://linkedin.com/in/your-linkedin-handle",
                "bg": "#0a66c2",
                "fg": "#ffffff",
                "icon": '<path fill="#ffffff" d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/>',
            },
            {
                "name": "Portfolio (dummy)",
                "href": "https://your-portfolio.example.com",
                "bg": "#0f766e",
                "fg": "#ffffff",
                "icon": '<path fill="#ffffff" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm6.93 6h-2.95a15.65 15.65 0 0 0-1.38-3.56A8.03 8.03 0 0 1 18.93 8zM12 4.04c.83 1.2 1.48 2.53 1.91 3.96h-3.82c.43-1.43 1.08-2.76 1.91-3.96zM4.26 14C4.1 13.36 4 12.69 4 12s.1-1.36.26-2h3.38c-.08.66-.14 1.32-.14 2s.06 1.34.14 2H4.26zm.82 2h2.95c.32 1.25.78 2.45 1.38 3.56A7.99 7.99 0 0 1 5.08 16zm2.95-8H5.08a7.99 7.99 0 0 1 4.33-3.56A15.65 15.65 0 0 0 8.03 8zM12 19.96c-.83-1.2-1.48-2.53-1.91-3.96h3.82c-.43 1.43-1.08 2.76-1.91 3.96zM14.34 14H9.66c-.09-.66-.16-1.32-.16-2s.07-1.35.16-2h4.68c.09.65.16 1.32.16 2s-.07 1.34-.16 2zm.25 5.56c.6-1.11 1.06-2.31 1.38-3.56h2.95a8.03 8.03 0 0 1-4.33 3.56zM16.36 14c.08-.66.14-1.32.14-2s-.06-1.34-.14-2h3.38c.16.64.26 1.31.26 2s-.1 1.36-.26 2h-3.38z"/>',
            },
            {
                "name": "your.email@example.com",
                "href": "mailto:your.email@example.com",
                "bg": "#374151",
                "fg": "#f9fafb",
                "icon": '<path fill="#f9fafb" d="M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 4-8 5-8-5V6l8 5 8-5v2z"/>',
            },
        ],
    },
]


def fetch_github_data(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "newton1306-profile-card",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def fetch_avatar_data_uri(avatar_url: str) -> str:
    req = urllib.request.Request(avatar_url, headers={"User-Agent": "newton1306-profile-card"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        content_type = resp.headers.get("Content-Type", "image/png").split(";")[0].strip()
        raw = resp.read()
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    """Return (current_streak, longest_streak) from chronological contribution days."""
    longest = 0
    running = 0
    for day in days:
        if day["contributionCount"] > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["date"] == today_str and days[idx]["contributionCount"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1

    return current, longest


def compute_top_languages(repos: list[dict], limit: int = 5) -> list[dict]:
    totals: dict[str, dict] = {}
    for repo in repos:
        langs = (repo.get("languages") or {}).get("edges") or []
        for edge in langs:
            name = edge["node"]["name"]
            color = edge["node"].get("color") or "#858585"
            size = edge["size"]
            if name not in totals:
                totals[name] = {"name": name, "color": color, "size": 0}
            totals[name]["size"] += size

    ranked = sorted(totals.values(), key=lambda x: x["size"], reverse=True)[:limit]
    total_size = sum(item["size"] for item in ranked) or 1
    for item in ranked:
        item["pct"] = item["size"] / total_size
    return ranked


def render_chip_rows() -> str:
    sections = []
    for row in CHIP_ROWS:
        chips = []
        cur_x = 138
        for item in row["items"]:
            label = item["name"]
            chip_w = 46 + len(label) * 8.2
            chip_inner = (
                f'<g transform="translate({cur_x:.1f}, 0)">'
                f'<rect width="{chip_w:.1f}" height="32" rx="8" fill="{item["bg"]}" />'
                f'<g transform="translate(10, 6)"><svg width="20" height="20" viewBox="0 0 24 24">{item["icon"]}</svg></g>'
                f'<text x="36" y="21" font-size="13.5" font-weight="600" fill="{item["fg"]}">{html.escape(label)}</text>'
                f'</g>'
            )
            if "href" in item:
                chip_inner = f'<a href="{html.escape(item["href"])}" target="_blank">{chip_inner}</a>'
            chips.append(chip_inner)
            cur_x += chip_w + 10

        sections.append(
            f'<g transform="translate(56, {row["y"]})">'
            f'<text x="0" y="21" font-size="13" font-weight="700" fill="#374151" letter-spacing="0.6">{html.escape(row["title"])}</text>'
            f'{"".join(chips)}'
            f'</g>'
        )
    return "".join(sections)


def render_svg(user: dict, avatar_uri: str) -> str:
    name = html.escape(user.get("name") or user["login"])
    login = html.escape(user["login"])
    raw_bio = (user.get("bio") or "").strip()

    calendar = user["contributionsCollection"]["contributionCalendar"]
    total_contributions = calendar["totalContributions"]
    weeks = calendar["weeks"]
    all_days = [day for week in weeks for day in week["contributionDays"]]
    current_streak, longest_streak = compute_streaks(all_days)
    top_langs = compute_top_languages(user["repositories"]["nodes"], limit=5)

    bio_lines = textwrap.wrap(raw_bio, width=48)[:2] if raw_bio else []
    bio_svg = ""
    for i, line in enumerate(bio_lines):
        y = 92 + i * 24
        bio_svg += (
            f'<text x="16" y="{y}" font-size="20" fill="#111827" '
            f'opacity="0.85">{html.escape(line)}</text>'
        )

    month_labels_svg = []
    last_month = None
    cells_svg = []

    for col_idx, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        first_date = days[0]["date"]
        month_num = int(first_date.split("-")[1])
        if month_num != last_month:
            if not (
                col_idx == 0
                and len(weeks) > 52
                and int(weeks[1]["contributionDays"][0]["date"].split("-")[1]) != month_num
            ):
                month_labels_svg.append(
                    f'<text x="{col_idx * 21}" y="52" font-size="14" fill="#374151">{MONTH_NAMES[month_num]}</text>'
                )
            last_month = month_num

        for day in days:
            dt = datetime.strptime(day["date"], "%Y-%m-%d")
            row_idx = (dt.weekday() + 1) % 7
            fill, opacity = LEVEL_COLORS.get(day["contributionLevel"], ("#111827", "0.08"))
            count = day["contributionCount"]
            label = f"{day['date']}: {count} contribution{'s' if count != 1 else ''}"
            cells_svg.append(
                f'<rect x="{col_idx * 21}" y="{row_idx * 21}" width="17" height="17" rx="2" '
                f'fill="{fill}" opacity="{opacity}">'
                f'<title>{html.escape(label)}</title></rect>'
            )

    bar_width = 1088.0
    lang_segments_svg = []
    lang_legend_svg = []
    cur_x = 0.0
    for idx, lang in enumerate(top_langs):
        seg_w = bar_width * lang["pct"] if idx < len(top_langs) - 1 else (bar_width - cur_x)
        lang_segments_svg.append(
            f'<rect x="{cur_x:.2f}" y="0" width="{seg_w:.2f}" height="12" fill="{lang["color"]}" />'
        )
        cur_x += seg_w

        legend_x = idx * 210
        pct_str = f"{lang['pct'] * 100:.1f}%"
        lang_legend_svg.append(
            f'<g transform="translate({legend_x}, 0)">'
            f'<circle cx="5" cy="-4" r="5" fill="{lang["color"]}" />'
            f'<text x="16" y="1" font-size="15" fill="#111827">{html.escape(lang["name"])} '
            f'<tspan fill="#374151" font-size="13">{pct_str}</tspan></text>'
            f'</g>'
        )

    chip_rows_svg = render_chip_rows()

    return f'''<svg width="1200" height="780" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 780" preserveAspectRatio="xMidYMid meet" style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Helvetica,Arial,sans-serif">
  <defs>
    <clipPath id="artboard-clip">
      <rect x="0" y="0" width="1200" height="780" rx="12" ry="12" />
    </clipPath>
    <clipPath id="avatar-clip">
      <circle cx="56" cy="56" r="56" />
    </clipPath>
    <clipPath id="lang-bar-clip">
      <rect x="0" y="0" width="1088" height="12" rx="6" ry="6" />
    </clipPath>
  </defs>
  <g clip-path="url(#artboard-clip)">
    <rect width="1200" height="780" fill="#c8dbe5" />

    <!-- Avatar -->
    <g transform="translate(56, 52)">
      <circle cx="56" cy="56" r="56" fill="#e5e7eb" stroke="#d1d5db" stroke-width="2" />
      <image href="{avatar_uri}" x="0" y="0" width="112" height="112" clip-path="url(#avatar-clip)" preserveAspectRatio="xMidYMid slice" />
    </g>

    <!-- Bio -->
    <g transform="translate(192, 50)">
      <text x="16" y="38" font-size="26" font-weight="600" fill="#111827">{name}</text>
      <text x="16" y="64" font-size="20" fill="#111827" opacity="0.75">@{login}</text>
      {bio_svg}
    </g>

    <!-- Streak stats -->
    <g transform="translate(776, 52)">
      <line x1="122.67" y1="24" x2="122.67" y2="96" stroke="#374151" stroke-opacity="0.25" stroke-width="1" />
      <line x1="245.33" y1="24" x2="245.33" y2="96" stroke="#374151" stroke-opacity="0.25" stroke-width="1" />

      <text x="61.33" y="61" text-anchor="middle" font-size="31" font-weight="600" fill="#111827">{total_contributions}</text>
      <text x="61.33" y="107" text-anchor="middle" font-size="14" fill="#374151">Total</text>

      <circle cx="184" cy="50.4" r="36" fill="none" stroke="#f59e0b" stroke-width="4.32" stroke-linecap="round" stroke-dasharray="185.48 40.72" stroke-dashoffset="20.36" transform="rotate(-90 184 50.4)" />
      <text x="184" y="61" text-anchor="middle" font-size="31" font-weight="600" fill="#111827">{current_streak}</text>
      <g transform="translate(167.44, -6.13)">
        <svg width="33.12" height="33.12" viewBox="0 0 24 24" fill="#f59e0b">
          <path d="M17.66,11.2C17.43,10.9 17.15,10.64 16.89,10.38C16.22,9.78 15.46,9.35 14.82,8.72C13.33,7.26 13,4.85 13.95,3C13,3.23 12.17,3.75 11.46,4.32C8.87,6.4 7.85,10.07 9.07,13.22C9.11,13.32 9.15,13.42 9.15,13.55C9.15,13.77 9,13.97 8.8,14.05C8.57,14.15 8.33,14.09 8.14,13.93C8.08,13.88 8.04,13.83 8,13.76C6.87,12.33 6.69,10.28 7.45,8.64C5.78,10 4.87,12.3 5,14.47C5.06,14.97 5.12,15.47 5.29,15.97C5.43,16.57 5.7,17.17 6,17.7C7.08,19.43 8.95,20.67 10.96,20.92C13.1,21.19 15.39,20.8 17.03,19.32C18.86,17.66 19.5,15 18.56,12.72L18.43,12.46C18.22,12 17.66,11.2 17.66,11.2Z" />
        </svg>
      </g>
      <text x="184" y="107" text-anchor="middle" font-size="14" fill="#374151">Current</text>

      <text x="306.67" y="61" text-anchor="middle" font-size="31" font-weight="600" fill="#111827">{longest_streak}</text>
      <text x="306.67" y="107" text-anchor="middle" font-size="14" fill="#374151">Longest</text>
    </g>

    <!-- Contribution Heatmap -->
    <g transform="translate(56, 206)">
      <text x="0" y="20" font-size="22" font-weight="600" fill="#111827">{total_contributions} contributions in the last year</text>
      {"".join(month_labels_svg)}
      <g transform="translate(0, 57)">
        {"".join(cells_svg)}
      </g>
      <g transform="translate(918, 212)">
        <text x="0" y="12" font-size="12" fill="#374151">Less</text>
        <rect x="42" y="2" width="12" height="12" rx="2" fill="#111827" opacity="0.08" />
        <rect x="58" y="2" width="12" height="12" rx="2" fill="#6098f7" />
        <rect x="74" y="2" width="12" height="12" rx="2" fill="#387bef" />
        <rect x="90" y="2" width="12" height="12" rx="2" fill="#2e63d5" />
        <rect x="106" y="2" width="12" height="12" rx="2" fill="#1e40af" />
        <text x="128" y="12" font-size="12" fill="#374151">More</text>
      </g>
    </g>

    <!-- Language Bar -->
    <g transform="translate(56, 472)">
      <g clip-path="url(#lang-bar-clip)">
        <rect width="1088" height="12" fill="#e1e4e8" />
        {"".join(lang_segments_svg)}
      </g>
      <g transform="translate(0, 34)">
        {"".join(lang_legend_svg)}
      </g>
    </g>

    <line x1="56" y1="534" x2="1144" y2="534" stroke="#374151" stroke-opacity="0.18" stroke-width="1" />

    <!-- Languages, Tech Stack, Hardware, and Contact -->
    {chip_rows_svg}
  </g>
</svg>
'''


def main() -> None:
    username = os.environ.get("GITHUB_REPOSITORY_OWNER") or os.environ.get("GH_USERNAME") or "newton1306"
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("Missing GITHUB_TOKEN environment variable.")

    user = fetch_github_data(username, token)
    avatar_uri = fetch_avatar_data_uri(user["avatarUrl"])
    svg = render_svg(user, avatar_uri)

    out_path = os.environ.get("OUTPUT_PATH", "profile-card.svg")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Generated {out_path} for @{username}")


if __name__ == "__main__":
    main()
