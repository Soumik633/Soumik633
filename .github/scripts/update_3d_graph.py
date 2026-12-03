"""Generate assets/contributions-3d.svg with a 3D isometric contribution graph."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path

from update_streak import (
    IST,
    USERNAME,
    compute_stats,
    fetch_all_contributions,
    fetch_graphql_contributions,
    fmt_date,
)

OUTPUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "contributions-3d.svg"

# (top, left, right) colors for levels 0..4 in dark theme
PALETTE = [
    ("#1E222A", "#191C23", "#15181E"),  # 0 contributions
    ("#0E4429", "#0A3620", "#072918"),  # level 1
    ("#006D32", "#005828", "#00441F"),  # level 2
    ("#26A641", "#1F8A36", "#186E2A"),  # level 3
    ("#39D353", "#2EB345", "#249137"),  # level 4
]


def shade_level(count: int, max_count: int) -> int:
    if count <= 0:
        return 0
    if max_count <= 1:
        return 4
    ratio = count / max_count
    if ratio <= 0.25:
        return 1
    if ratio <= 0.50:
        return 2
    if ratio <= 0.75:
        return 3
    return 4


def iso_bar(
    cx: float,
    cy: float,
    sx: float,
    sy: float,
    h: float,
    colors: tuple[str, str, str],
    tooltip: str,
) -> str:
    top_c, left_c, right_c = colors
    top_pts = (
        f"{cx:.1f},{cy - sy - h:.1f} "
        f"{cx + sx:.1f},{cy - h:.1f} "
        f"{cx:.1f},{cy + sy - h:.1f} "
        f"{cx - sx:.1f},{cy - h:.1f}"
    )
    left_pts = (
        f"{cx - sx:.1f},{cy - h:.1f} "
        f"{cx:.1f},{cy + sy - h:.1f} "
        f"{cx:.1f},{cy + sy:.1f} "
        f"{cx - sx:.1f},{cy:.1f}"
    )
    right_pts = (
        f"{cx:.1f},{cy + sy - h:.1f} "
        f"{cx + sx:.1f},{cy - h:.1f} "
        f"{cx + sx:.1f},{cy:.1f} "
        f"{cx:.1f},{cy + sy:.1f}"
    )
    return (
        f"  <g>\n"
        f"    <title>{tooltip}</title>\n"
        f'    <polygon points="{left_pts}" fill="{left_c}"/>\n'
        f'    <polygon points="{right_pts}" fill="{right_c}"/>\n'
        f'    <polygon points="{top_pts}" fill="{top_c}"/>\n'
        f"  </g>"
    )


def render_3d_svg(contributions: dict[date, int], created: date, today: date) -> str:
    # Last 53 weeks (Sunday-aligned) ending on the week containing `today`
    days_since_sunday = (today.weekday() + 1) % 7
    current_sunday = today - timedelta(days=days_since_sunday)
    start_sunday = current_sunday - timedelta(weeks=52)

    one_year_ago = today - timedelta(days=365)
    year_contribs = {
        d: contributions.get(d, 0)
        for d in (one_year_ago + timedelta(days=i) for i in range(366))
    }
    total_1y = sum(year_contribs.values())
    busiest_date = max(year_contribs, key=lambda d: year_contribs[d])
    busiest_count = year_contribs[busiest_date]

    stats = compute_stats(contributions, created, today, is_public_only=True)
    max_grid = max(
        (contributions.get(start_sunday + timedelta(days=i), 0) for i in range(53 * 7)),
        default=1,
    )
    max_grid = max(max_grid, 1)

    sx = 11.4
    sy = 5.7
    origin_x = 152.0
    origin_y = 118.0

    bars: list[str] = []
    for w in range(53):
        for d in range(7):
            cur = start_sunday + timedelta(days=w * 7 + d)
            if cur > today:
                continue
            count = contributions.get(cur, 0)
            cx = origin_x + (w - d) * sx
            cy = origin_y + (w + d) * sy
            h = 3.0 if count == 0 else 7.0 + (count / max_grid) * 82.0
            lvl = shade_level(count, max_grid)
            noun = "contribution" if count == 1 else "contributions"
            tip = f"{count} {noun} on {cur.strftime('%b')} {cur.day}, {cur.year}"
            bars.append(iso_bar(cx, cy, sx - 0.8, sy - 0.4, h, PALETTE[lvl], tip))

    year_range_label = (
        f"{one_year_ago.strftime('%b')} {one_year_ago.day}, {one_year_ago.year}"
        f" - {today.strftime('%b')} {today.day}, {today.year}"
    )
    busiest_label = f"{busiest_date.strftime('%b')} {busiest_date.day}, {busiest_date.year}"

    bars_svg = "\n".join(bars)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="480" viewBox="0 0 840 480" role="img" aria-label="3D GitHub contribution graph">
  <defs>
    <style>
      .bg {{ fill: #14161B; stroke: #262A33; stroke-width: 1; }}
      .kicker {{ fill: #C3C8D4; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 13px; font-weight: 500; }}
      .big {{ fill: #39D353; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 36px; font-weight: 700; }}
      .unit {{ fill: #ECEEF2; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 500; }}
      .sub {{ fill: #8B92A1; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 12px; font-weight: 400; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="839" height="479" rx="12" class="bg"/>

  <!-- Top-right callouts -->
  <text x="540" y="54" class="kicker">1 year total</text>
  <text x="605" y="92" text-anchor="end" class="big">{total_1y:,}</text>
  <text x="615" y="76" class="unit">contributions</text>
  <text x="615" y="94" class="sub">{year_range_label}</text>

  <text x="540" y="138" class="kicker">Busiest day</text>
  <text x="605" y="176" text-anchor="end" class="big">{busiest_count}</text>
  <text x="615" y="160" class="unit">{"contribution" if busiest_count == 1 else "contributions"}</text>
  <text x="615" y="178" class="sub">{busiest_label}</text>

  <!-- 3D Isometric Contribution Bars -->
{bars_svg}

  <!-- Bottom-left callouts -->
  <text x="48" y="302" class="kicker">Longest streak</text>
  <text x="108" y="342" text-anchor="end" class="big">{stats["longest_len"]}</text>
  <text x="118" y="326" class="unit">{"day" if stats["longest_len"] == 1 else "days"}</text>
  <text x="118" y="344" class="sub">{stats["longest_range"]}</text>

  <text x="48" y="388" class="kicker">Current streak</text>
  <text x="108" y="428" text-anchor="end" class="big">{stats["curr_len"]}</text>
  <text x="118" y="412" class="unit">{"day" if stats["curr_len"] == 1 else "days"}</text>
  <text x="118" y="430" class="sub">{stats["curr_range"]}</text>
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

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_3d_svg(all_contribs, created, today), encoding="utf-8")
    print(f"Updated {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
