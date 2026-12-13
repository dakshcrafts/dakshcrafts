#!/usr/bin/env python3
"""Generate dark red-orange GitHub statistics SVG cards using GitHub's official APIs."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GH_USERNAME", "dakshcrafts").strip() or "dakshcrafts"
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUT_DIR = Path(os.environ.get("STATS_OUT_DIR", "assets/stats"))

BG = "#0D0D0F"
CARD = "#171719"
PRIMARY = "#FF5722"
SECONDARY = "#FF8A3D"
TEXT = "#F5F5F5"
MUTED = "#A0A0A0"
BORDER = "#2D2426"

LANG_COLORS = {
    "Python": "#FF5722",
    "C": "#FF8A3D",
    "C++": "#F97316",
    "HTML": "#EF4444",
    "CSS": "#FB923C",
    "JavaScript": "#FBBF24",
    "PowerShell": "#EA580C",
    "Shell": "#DC2626",
}


def api_request(url: str, payload: dict[str, Any] | None = None) -> Any:
    headers = {
        "User-Agent": f"{USERNAME}-readme-stats-generator",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_rest_data(username: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, int]]:
    user = api_request(f"https://api.github.com/users/{username}")
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = api_request(
            f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&page={page}"
        )
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        langs_url = repo.get("languages_url")
        if not langs_url:
            continue
        try:
            repo_langs = api_request(langs_url)
            if isinstance(repo_langs, dict):
                for lang, count in repo_langs.items():
                    if isinstance(count, int) and count > 0:
                        lang_bytes[lang] = lang_bytes.get(lang, 0) + count
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue

    return user, repos, lang_bytes


def fetch_graphql_contributions(username: str) -> dict[str, Any] | None:
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
              }
            }
          }
        }
      }
    }
    """
    try:
        res = api_request(
            "https://api.github.com/graphql",
            payload={"query": query, "variables": {"login": username}},
        )
        if isinstance(res, dict) and "errors" not in res:
            return res.get("data", {}).get("user", {}).get("contributionsCollection")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    return None


def fetch_public_contributions(username: str) -> dict[str, Any] | None:
    """Fallback to GitHub's public contributions calendar HTML when GraphQL is unavailable."""
    try:
        req = urllib.request.Request(
            f"https://github.com/users/{username}/contributions",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", errors="ignore")
    except (urllib.error.URLError, TimeoutError):
        return None

    total_match = re.search(r"([0-9,]+)\s+contributions?\s+in\s+the\s+last\s+year", page)
    total_contribs = int(total_match.group(1).replace(",", "")) if total_match else 0

    tip_map: dict[str, int] = {}
    for m in re.finditer(r'for="(contribution-day-component-[^"]+)"[^>]*>([^<]+)</tool-tip>', page):
        cid, text = m.group(1), m.group(2).strip()
        cnt_m = re.match(r"^(\d+)\s+contribution", text)
        tip_map[cid] = int(cnt_m.group(1)) if cnt_m else 0

    cols: dict[int, list[tuple[int, dict[str, Any]]]] = {}
    for m in re.finditer(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-(\d+)-(\d+))"[^>]*data-level="(\d)"',
        page,
    ):
        date_str, cid = m.group(1), m.group(2)
        row, col, lvl = int(m.group(3)), int(m.group(4)), int(m.group(5))
        cnt = tip_map.get(cid, lvl if lvl > 0 else 0)
        cols.setdefault(col, []).append((row, {"date": date_str, "contributionCount": cnt}))

    if not cols:
        return None

    weeks = []
    for col in sorted(cols.keys()):
        days_sorted = [d for _, d in sorted(cols[col], key=lambda item: item[0])]
        weeks.append({"contributionDays": days_sorted})

    if total_contribs == 0:
        total_contribs = sum(d["contributionCount"] for w in weeks for d in w["contributionDays"])

    return {
        "contributionCalendar": {
            "totalContributions": total_contribs,
            "weeks": weeks,
        }
    }


def compute_streaks(days: list[dict[str, Any]]) -> tuple[int, int]:
    if not days:
        return 0, 0
    sorted_days = sorted(days, key=lambda d: d["date"])
    longest = 0
    run = 0
    for d in sorted_days:
        if d.get("contributionCount", 0) > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    current = 0
    idx = len(sorted_days) - 1
    # If today has 0 contributions yet, allow yesterday to continue the active streak
    if idx >= 0 and sorted_days[idx].get("contributionCount", 0) == 0:
        idx -= 1
    while idx >= 0 and sorted_days[idx].get("contributionCount", 0) > 0:
        current += 1
        idx -= 1
    return current, longest


def safe_write_svg(path: Path, svg_text: str) -> None:
    if not svg_text.lstrip().startswith("<svg") or "</svg>" not in svg_text:
        raise ValueError(f"Invalid SVG generated for {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".svg.tmp")
    tmp.write_text(svg_text, encoding="utf-8")
    tmp.replace(path)


def render_overview_svg(
    user: dict[str, Any],
    repos: list[dict[str, Any]],
    contrib: dict[str, Any] | None,
) -> str:
    owned = [r for r in repos if not r.get("fork")]
    public_repos = int(user.get("public_repos", len(repos)))
    followers = int(user.get("followers", 0))
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in owned)
    total_forks = sum(int(r.get("forks_count", 0)) for r in owned)

    if contrib and contrib.get("contributionCalendar"):
        cal = contrib["contributionCalendar"]
        total_contribs = str(cal.get("totalContributions", 0))
        if "totalCommitContributions" in contrib:
            sixth_label = "Commits (1Y)"
            sixth_val = str(contrib.get("totalCommitContributions", 0))
        else:
            all_days = [d for w in cal.get("weeks", []) for d in w.get("contributionDays", [])]
            _, longest = compute_streaks(all_days)
            sixth_label = "Longest Streak"
            sixth_val = f"{longest}d"
    else:
        total_contribs = "N/A"
        sixth_label = "Commits (1Y)"
        sixth_val = "N/A"

    metrics = [
        ("Public Repos", str(public_repos)),
        ("Total Stars", str(total_stars)),
        ("Total Forks", str(total_forks)),
        ("Followers", str(followers)),
        ("Contributions (1Y)", total_contribs),
        (sixth_label, sixth_val),
    ]

    cells = []
    for idx, (label, val) in enumerate(metrics):
        col = idx % 3
        row = idx // 3
        x = 22 + col * 154
        y = 58 + row * 68
        cells.append(
            f'<rect x="{x}" y="{y}" width="142" height="56" rx="8" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="{x + 12}" y="{y + 23}" class="mono" font-size="10" fill="{MUTED}">{html.escape(label)}</text>'
            f'<text x="{x + 12}" y="{y + 44}" class="sans" font-size="18" font-weight="700" fill="{TEXT}">{html.escape(val)}</text>'
        )

    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d UTC")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 210" width="495" height="210" role="img" aria-label="GitHub Overview Statistics for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="ovBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
    .sans {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
  </style>
  <rect x="1" y="1" width="493" height="208" rx="12" fill="{CARD}" stroke="url(#ovBorder)" stroke-width="1.4"/>
  <circle cx="22" cy="26" r="4" fill="{PRIMARY}"/>
  <text x="34" y="30" class="sans" font-size="14" font-weight="700" fill="{TEXT}">GitHub Overview</text>
  <text x="473" y="30" text-anchor="end" class="mono" font-size="10" fill="{SECONDARY}">@{html.escape(USERNAME)}</text>
  <line x1="20" y1="44" x2="475" y2="44" stroke="{BORDER}" stroke-width="1"/>
  {"".join(cells)}
  <text x="22" y="198" class="mono" font-size="9" fill="{MUTED}">Synced via GitHub API · {updated}</text>
</svg>"""


def render_languages_svg(lang_bytes: dict[str, int]) -> str:
    total = sum(lang_bytes.values())
    if total <= 0:
        raise ValueError("No language bytes detected")

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top = sorted_langs[:5]
    other_bytes = sum(v for _, v in sorted_langs[5:])
    if other_bytes > 0:
        top.append(("Other", other_bytes))

    bar_x = 22
    bar_w = 451
    bar_segments = []
    cur_x = float(bar_x)
    fallback_palette = [PRIMARY, SECONDARY, "#EF4444", "#FB923C", "#FBBF24", "#71717A"]

    legend_items = []
    for i, (lang, b) in enumerate(top):
        pct = (b / total) * 100.0
        seg_w = (b / total) * bar_w
        color = LANG_COLORS.get(lang, fallback_palette[i % len(fallback_palette)])
        if seg_w > 0:
            bar_segments.append(
                f'<rect x="{cur_x:.2f}" y="62" width="{seg_w:.2f}" height="12" fill="{color}"/>'
            )
            cur_x += seg_w

        col = i % 2
        row = i // 2
        lx = 22 + col * 230
        ly = 104 + row * 32
        legend_items.append(
            f'<circle cx="{lx + 6}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" class="sans" font-size="12" font-weight="600" fill="{TEXT}">{html.escape(lang)}</text>'
            f'<text x="{lx + 212}" y="{ly}" text-anchor="end" class="mono" font-size="11" fill="{SECONDARY}">{pct:.1f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 210" width="495" height="210" role="img" aria-label="Most Used Languages for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="langBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="62" width="{bar_w}" height="12" rx="6"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
    .sans {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
  </style>
  <rect x="1" y="1" width="493" height="208" rx="12" fill="{CARD}" stroke="url(#langBorder)" stroke-width="1.4"/>
  <circle cx="22" cy="26" r="4" fill="{SECONDARY}"/>
  <text x="34" y="30" class="sans" font-size="14" font-weight="700" fill="{TEXT}">Most Used Languages</text>
  <text x="473" y="30" text-anchor="end" class="mono" font-size="10" fill="{MUTED}">OWNED REPOS</text>
  <line x1="20" y1="44" x2="475" y2="44" stroke="{BORDER}" stroke-width="1"/>
  <rect x="{bar_x}" y="62" width="{bar_w}" height="12" rx="6" fill="{BG}"/>
  <g clip-path="url(#barClip)">{"".join(bar_segments)}</g>
  {"".join(legend_items)}
  <text x="22" y="198" class="mono" font-size="9" fill="{MUTED}">Weighted by repository language bytes</text>
</svg>"""


def render_contribution_graph_svg(contrib: dict[str, Any]) -> str:
    cal = contrib.get("contributionCalendar")
    if not cal or not cal.get("weeks"):
        raise ValueError("Contribution calendar unavailable")

    all_days = [d for w in cal["weeks"] for d in w.get("contributionDays", []) if d.get("date")]
    all_days.sort(key=lambda d: d["date"])
    recent = all_days[-30:]
    if not recent:
        raise ValueError("No recent contribution days")

    counts = [int(d.get("contributionCount", 0)) for d in recent]
    dates = [str(d.get("date", "")) for d in recent]
    max_val = max(max(counts), 4)
    total_30d = sum(counts)
    peak_val = max(counts)

    chart_x0 = 56.0
    chart_x1 = 886.0
    chart_y0 = 64.0
    chart_y1 = 178.0
    chart_w = chart_x1 - chart_x0
    chart_h = chart_y1 - chart_y0

    n = len(recent)
    pts: list[tuple[float, float, int, str]] = []
    for i, (c, dt_str) in enumerate(zip(counts, dates)):
        x = chart_x0 + (i / max(n - 1, 1)) * chart_w
        y = chart_y1 - (c / max_val) * chart_h
        pts.append((x, y, c, dt_str))

    line_d = " ".join(
        f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y, _, _) in enumerate(pts)
    )
    area_d = f"{line_d} L {pts[-1][0]:.1f} {chart_y1:.1f} L {pts[0][0]:.1f} {chart_y1:.1f} Z"

    grid_lines = []
    for step_idx in range(5):
        frac = step_idx / 4.0
        gy = chart_y1 - frac * chart_h
        gval = int(round(frac * max_val))
        grid_lines.append(
            f'<line x1="{chart_x0:.1f}" y1="{gy:.1f}" x2="{chart_x1:.1f}" y2="{gy:.1f}" stroke="{BORDER}" stroke-width="1" stroke-dasharray="3 4"/>'
            f'<text x="{chart_x0 - 10:.1f}" y="{gy + 3.5:.1f}" text-anchor="end" class="mono" font-size="9.5" fill="{MUTED}">{gval}</text>'
        )

    x_labels = []
    for i in range(0, n, 5):
        x, _, _, dt_str = pts[i]
        short_dt = dt_str[5:]
        x_labels.append(
            f'<text x="{x:.1f}" y="{chart_y1 + 18:.1f}" text-anchor="middle" class="mono" font-size="9.5" fill="{MUTED}">{html.escape(short_dt)}</text>'
        )
    if (n - 1) % 5 != 0:
        x, _, _, dt_str = pts[-1]
        x_labels.append(
            f'<text x="{x:.1f}" y="{chart_y1 + 18:.1f}" text-anchor="middle" class="mono" font-size="9.5" fill="{MUTED}">{html.escape(dt_str[5:])}</text>'
        )

    dots = []
    for x, y, c, _ in pts:
        r = "3.4" if c > 0 else "2.1"
        fill = TEXT if c == peak_val and peak_val > 0 else (SECONDARY if c > 0 else "#2E2E35")
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{CARD}" stroke-width="1.2"/>')

    summary = f"Last 30 Days: {total_30d} contributions  ·  Peak Day: {peak_val}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 222" width="920" height="222" role="img" aria-label="Contribution Activity Graph for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="cgBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
    <linearGradient id="cgArea" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{PRIMARY}" stop-opacity="0.38"/>
      <stop offset="75%" stop-color="{SECONDARY}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="cgLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
    .sans {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
  </style>
  <rect x="1" y="1" width="918" height="220" rx="12" fill="{CARD}" stroke="url(#cgBorder)" stroke-width="1.4"/>
  <circle cx="24" cy="26" r="4" fill="{SECONDARY}"/>
  <text x="36" y="30" class="sans" font-size="14" font-weight="700" fill="{TEXT}">Contribution Graph</text>
  <text x="896" y="30" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="{SECONDARY}">{html.escape(summary)}</text>
  <line x1="22" y1="46" x2="898" y2="46" stroke="{BORDER}" stroke-width="1"/>
  {"".join(grid_lines)}
  <path d="{area_d}" fill="url(#cgArea)"/>
  <path d="{line_d}" fill="none" stroke="url(#cgLine)" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>
  {"".join(dots)}
  {"".join(x_labels)}
</svg>"""


def render_contributions_svg(contrib: dict[str, Any]) -> str:
    cal = contrib.get("contributionCalendar")
    if not cal or not cal.get("weeks"):
        raise ValueError("Contribution calendar unavailable")

    weeks = cal["weeks"][-52:]
    all_days = [d for w in weeks for d in w.get("contributionDays", [])]
    total_contribs = int(cal.get("totalContributions", 0))
    cur_streak, longest_streak = compute_streaks(all_days)
    max_day = max((int(d.get("contributionCount", 0)) for d in all_days), default=0)

    def color_for(count: int) -> str:
        if count <= 0:
            return "#1F1F24"
        if max_day <= 1:
            return PRIMARY
        ratio = count / max_day
        if ratio <= 0.25:
            return "#5C1D0C"
        if ratio <= 0.50:
            return "#9E2F10"
        if ratio <= 0.75:
            return PRIMARY
        return SECONDARY

    cells = []
    start_x = 24
    start_y = 66
    step = 16.8
    for wi, week in enumerate(weeks):
        days = week.get("contributionDays", [])
        for di, day in enumerate(days[:7]):
            c = int(day.get("contributionCount", 0))
            x = start_x + wi * step
            y = start_y + di * 15.5
            cells.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="12" height="12" rx="2.5" fill="{color_for(c)}"/>'
            )

    summary = (
        f"Total (1Y): {total_contribs}  ·  Current Streak: {cur_streak}d  ·  Longest Streak: {longest_streak}d"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 218" width="920" height="218" role="img" aria-label="Contribution Activity Heatmap for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="caBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
    .sans {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
  </style>
  <rect x="1" y="1" width="918" height="216" rx="12" fill="{CARD}" stroke="url(#caBorder)" stroke-width="1.4"/>
  <circle cx="24" cy="26" r="4" fill="{PRIMARY}"/>
  <text x="36" y="30" class="sans" font-size="14" font-weight="700" fill="{TEXT}">Contribution Activity</text>
  <text x="896" y="30" text-anchor="end" class="mono" font-size="11" font-weight="600" fill="{SECONDARY}">{html.escape(summary)}</text>
  <line x1="22" y1="46" x2="898" y2="46" stroke="{BORDER}" stroke-width="1"/>
  {"".join(cells)}
  <text x="24" y="198" class="mono" font-size="9.5" fill="{MUTED}">52-week GitHub contribution calendar</text>
  <text x="802" y="198" text-anchor="end" class="mono" font-size="9.5" fill="{MUTED}">Less</text>
  <rect x="810" y="189" width="11" height="11" rx="2" fill="#1F1F24"/>
  <rect x="825" y="189" width="11" height="11" rx="2" fill="#5C1D0C"/>
  <rect x="840" y="189" width="11" height="11" rx="2" fill="#9E2F10"/>
  <rect x="855" y="189" width="11" height="11" rx="2" fill="{PRIMARY}"/>
  <rect x="870" y="189" width="11" height="11" rx="2" fill="{SECONDARY}"/>
  <text x="886" y="198" class="mono" font-size="9.5" fill="{MUTED}">More</text>
</svg>"""


def render_highlights_svg(repos: list[dict[str, Any]]) -> str:
    owned = [r for r in repos if not r.get("fork") and r.get("name") != USERNAME]
    ranked = sorted(
        owned,
        key=lambda r: (
            int(r.get("stargazers_count", 0)),
            int(r.get("forks_count", 0)),
            r.get("pushed_at", ""),
        ),
        reverse=True,
    )[:4]
    if not ranked:
        raise ValueError("No non-fork repositories found")

    cards = []
    for idx, repo in enumerate(ranked):
        col = idx % 2
        row = idx // 2
        x = 22 + col * 442
        y = 58 + row * 74
        name = str(repo.get("name", ""))[:30]
        lang = str(repo.get("language") or "Code")
        stars = int(repo.get("stargazers_count", 0))
        forks = int(repo.get("forks_count", 0))
        color = LANG_COLORS.get(lang, SECONDARY)
        cards.append(
            f'<rect x="{x}" y="{y}" width="432" height="62" rx="8" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="{x + 14}" y="{y + 24}" class="sans" font-size="13" font-weight="700" fill="{TEXT}">{html.escape(name)}</text>'
            f'<circle cx="{x + 20}" cy="{y + 44}" r="4" fill="{color}"/>'
            f'<text x="{x + 30}" y="{y + 48}" class="mono" font-size="10.5" fill="{MUTED}">{html.escape(lang)}</text>'
            f'<text x="{x + 416}" y="{y + 24}" text-anchor="end" class="mono" font-size="11" fill="{SECONDARY}">Stars: {stars}  ·  Forks: {forks}</text>'
            f'<text x="{x + 416}" y="{y + 48}" text-anchor="end" class="mono" font-size="9.5" fill="{MUTED}">github.com/{html.escape(USERNAME)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 218" width="920" height="218" role="img" aria-label="Repository Highlights for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="rhBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{PRIMARY}"/>
      <stop offset="100%" stop-color="{SECONDARY}"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
    .sans {{ font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
  </style>
  <rect x="1" y="1" width="918" height="216" rx="12" fill="{CARD}" stroke="url(#rhBorder)" stroke-width="1.4"/>
  <circle cx="24" cy="26" r="4" fill="{SECONDARY}"/>
  <text x="36" y="30" class="sans" font-size="14" font-weight="700" fill="{TEXT}">Repository Highlights</text>
  <text x="896" y="30" text-anchor="end" class="mono" font-size="10" fill="{MUTED}">TOP OWNED REPOSITORIES</text>
  <line x1="22" y1="44" x2="898" y2="44" stroke="{BORDER}" stroke-width="1"/>
  {"".join(cards)}
</svg>"""


def main() -> int:
    try:
        user, repos, lang_bytes = fetch_rest_data(USERNAME)
    except Exception as exc:
        print(f"Warning: REST fetch failed ({type(exc).__name__}); keeping existing SVGs.", file=sys.stderr)
        return 0

    contrib = fetch_graphql_contributions(USERNAME) or fetch_public_contributions(USERNAME)

    try:
        safe_write_svg(OUT_DIR / "github-overview.svg", render_overview_svg(user, repos, contrib))
        print("Updated github-overview.svg")
    except Exception as exc:
        print(f"Skipped github-overview.svg: {exc}", file=sys.stderr)

    try:
        safe_write_svg(OUT_DIR / "top-languages.svg", render_languages_svg(lang_bytes))
        print("Updated top-languages.svg")
    except Exception as exc:
        print(f"Skipped top-languages.svg: {exc}", file=sys.stderr)

    if contrib:
        try:
            safe_write_svg(OUT_DIR / "contribution-activity.svg", render_contributions_svg(contrib))
            print("Updated contribution-activity.svg")
        except Exception as exc:
            print(f"Skipped contribution-activity.svg: {exc}", file=sys.stderr)
        try:
            safe_write_svg(OUT_DIR / "contribution-graph.svg", render_contribution_graph_svg(contrib))
            print("Updated contribution-graph.svg")
        except Exception as exc:
            print(f"Skipped contribution-graph.svg: {exc}", file=sys.stderr)
    else:
        print("Note: GraphQL contribution calendar unavailable; preserved existing contribution-activity.svg.")

    try:
        safe_write_svg(OUT_DIR / "repository-highlights.svg", render_highlights_svg(repos))
        print("Updated repository-highlights.svg")
    except Exception as exc:
        print(f"Skipped repository-highlights.svg: {exc}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
