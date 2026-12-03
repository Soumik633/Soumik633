"""Generate assets/streak.svg with 4-column GitHub contribution stats."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Soumik633")
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "streak.svg"
IST = timezone(timedelta(hours=5, minutes=30))


def fetch_text(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (GitHub-Profile-Streak-Updater)",
            "Accept": "text/html,application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def fetch_graphql_contributions(username: str, token: str, today: date) -> tuple[dict[date, int], date]:
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        createdAt
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """

    def run_query(start_iso: str, end_iso: str) -> dict:
        payload = json.dumps(
            {
                "query": query,
                "variables": {"login": username, "from": start_iso, "to": end_iso},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "GitHub-Profile-Streak-Updater",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    first_res = run_query(f"{today.year}-01-01T00:00:00Z", f"{today.year}-12-31T23:59:59Z")
    user_data = first_res["data"]["user"]
    created = date.fromisoformat(user_data["createdAt"][:10])

    all_contribs: dict[date, int] = {}
    for week in user_data["contributionsCollection"]["contributionCalendar"]["weeks"]:
        for day in week["contributionDays"]:
            all_contribs[date.fromisoformat(day["date"])] = day["contributionCount"]

    for year in range(created.year, today.year):
        res = run_query(f"{year}-01-01T00:00:00Z", f"{year}-12-31T23:59:59Z")
        weeks = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for day in week["contributionDays"]:
                all_contribs[date.fromisoformat(day["date"])] = day["contributionCount"]

    return all_contribs, created


def fetch_all_contributions(username: str, current_year: int) -> dict[date, int]:
    all_contribs: dict[date, int] = {}
    for year in range(current_year, current_year - 10, -1):
        year_contribs = fetch_year_contributions(username, year)
        if not any(year_contribs.values()):
            if year < current_year:
                break
        all_contribs.update(year_contribs)
    return all_contribs


def fetch_year_contributions(username: str, year: int) -> dict[date, int]:
    url = f"https://github.com/users/{username}/contributions?from={year}-01-01&to={year}-12-31"
    html = fetch_text(url)

    id_to_date: dict[str, date] = {}
    for m in re.finditer(
        r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"|id="([^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"',
        html,
    ):
        d_str = m.group(1) or m.group(4)
        el_id = m.group(2) or m.group(3)
        id_to_date[el_id] = date.fromisoformat(d_str)

    contributions: dict[date, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>',
        html,
    ):
        el_id, text = m.group(1), m.group(2).strip()
        if el_id not in id_to_date:
            continue
        if text.startswith("No contributions"):
            count = 0
        else:
            num_match = re.match(r"(\d+)\s+contribution", text)
            count = int(num_match.group(1)) if num_match else 0
        contributions[id_to_date[el_id]] = count

    return contributions


def fmt_date(d: date) -> str:
    return f"{d.strftime('%b')} {d.day}"


def fmt_range(start: date, end: date) -> str:
    if start == end:
        return fmt_date(start)
    return f"{fmt_date(start)} - {fmt_date(end)}"


def compute_stats(
    contributions: dict[date, int], created: date, today: date, is_public_only: bool = True
) -> dict[str, object]:
    total = sum(v for d, v in contributions.items() if created <= d <= today)
    today_count = contributions.get(today, 0)

    # Longest streak
    longest_len = 0
    longest_start = today
    longest_end = today
    run_len = 0
    run_start = created

    cur = created
    while cur <= today:
        if contributions.get(cur, 0) > 0:
            if run_len == 0:
                run_start = cur
            run_len += 1
            if run_len >= longest_len:
                longest_len = run_len
                longest_start = run_start
                longest_end = cur
        else:
            run_len = 0
        cur += timedelta(days=1)

    # Current streak (ending today, or yesterday if today has 0 so far)
    streak_end = today if contributions.get(today, 0) > 0 else today - timedelta(days=1)
    curr_len = 0
    curr_start = streak_end
    check = streak_end
    while check >= created and contributions.get(check, 0) > 0:
        curr_len += 1
        curr_start = check
        check -= timedelta(days=1)

    created_label = f"{created.strftime('%b')} {created.day}, {created.year} - Present"
    curr_range = fmt_range(curr_start, streak_end) if curr_len > 0 else fmt_date(today)
    longest_range = fmt_range(longest_start, longest_end) if longest_len > 0 else fmt_date(today)

    return {
        "total": total,
        "total_label": "Total Public Contributions" if is_public_only else "Total Contributions",
        "created_label": created_label,
        "curr_len": curr_len,
        "curr_range": curr_range,
        "longest_len": longest_len,
        "longest_range": longest_range,
        "today_count": today_count,
        "today_label": fmt_date(today),
    }


def render_svg(stats: dict[str, object]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="195" viewBox="0 0 840 195" role="img" aria-label="GitHub contribution statistics">
  <defs>
    <style>
      .bg {{ fill: #14161B; stroke: #262A33; stroke-width: 1; }}
      .divider {{ stroke: #262A33; stroke-width: 1; }}
      .num {{ fill: #ECEEF2; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 28px; font-weight: 700; text-anchor: middle; }}
      .label {{ fill: #C3C8D4; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 400; text-anchor: middle; }}
      .label-bold {{ fill: #ECEEF2; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 700; text-anchor: middle; }}
      .date {{ fill: #8B92A1; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 12px; font-weight: 400; text-anchor: middle; }}
      .ring {{ fill: none; stroke: #9B8AE0; stroke-width: 5; }}
      .fire {{ fill: #9B8AE0; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="194" rx="12" class="bg"/>

  <!-- Column dividers (4 columns of 210px each) -->
  <line x1="210" y1="28" x2="210" y2="167" class="divider"/>
  <line x1="420" y1="28" x2="420" y2="167" class="divider"/>
  <line x1="630" y1="28" x2="630" y2="167" class="divider"/>

  <!-- Column 1: Total Contributions -->
  <text x="105" y="76" class="num">{stats["total"]}</text>
  <text x="105" y="114" class="label">{stats["total_label"]}</text>
  <text x="105" y="142" class="date">{stats["created_label"]}</text>

  <!-- Column 2: Current Streak -->
  <circle cx="315" cy="70" r="34" class="ring"/>
  <circle cx="315" cy="36" r="10" fill="#14161B"/>
  <path d="M315 26 C315 26 320.5 31.2 320.5 35.8 C320.5 38.9 318 41.2 315 41.2 C312 41.2 309.5 38.9 309.5 35.8 C309.5 34 310.3 32.1 311.5 30.8 C311.6 32.3 312.6 33.1 313.4 33.1 C312.8 30.8 313.8 27.9 315 26 Z" class="fire"/>
  <text x="315" y="80" class="num">{stats["curr_len"]}</text>
  <text x="315" y="132" class="label-bold">Current Streak</text>
  <text x="315" y="158" class="date">{stats["curr_range"]}</text>

  <!-- Column 3: Longest Streak -->
  <text x="525" y="76" class="num">{stats["longest_len"]}</text>
  <text x="525" y="114" class="label">Longest Streak</text>
  <text x="525" y="142" class="date">{stats["longest_range"]}</text>

  <!-- Column 4: Today's Contributions -->
  <text x="735" y="76" class="num">{stats["today_count"]}</text>
  <text x="735" y="114" class="label">Today&apos;s Contributions</text>
  <text x="735" y="142" class="date">{stats["today_label"]}</text>
</svg>
"""


def main() -> None:
    today = datetime.now(IST).date()
    token = os.environ.get("CONTRIB_TOKEN", "").strip()
    if token:
        all_contribs, created = fetch_graphql_contributions(USERNAME, token, today)
    else:
        all_contribs = fetch_all_contributions(USERNAME, today.year)
        active_dates = [d for d, count in all_contribs.items() if count > 0]
        created = min(active_dates) if active_dates else date(today.year, 1, 1)

    stats = compute_stats(all_contribs, created, today, is_public_only=not bool(token))
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_svg(stats), encoding="utf-8")
    print(f"Updated {OUTPUT_PATH}: {stats}")


if __name__ == "__main__":
    main()
