"""Generate assets/github-stats.svg using CONTRIB_TOKEN (includes private commits)."""

from __future__ import annotations

import html
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Soumik633")
OUTPUT_PATH = Path(__file__).resolve().parents[2] / "assets" / "github-stats.svg"
IST = timezone(timedelta(hours=5, minutes=30))


def fetch_graphql_stats(username: str, token: str) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    one_year_ago = now - timedelta(days=365)
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        name
        followers {
          totalCount
        }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          nodes {
            stargazerCount
          }
        }
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          restrictedContributionsCount
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoriesWithContributedCommits
        }
      }
    }
    """
    payload = json.dumps(
        {
            "query": query,
            "variables": {
                "login": username,
                "from": one_year_ago.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "GitHub-Profile-Stats-Updater",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    user = data["data"]["user"]
    cc = user["contributionsCollection"]
    stars = sum(n["stargazerCount"] for n in user["repositories"]["nodes"])
    commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
    prs = cc["totalPullRequestContributions"]
    issues = cc["totalIssueContributions"]
    contributed_to = cc["totalRepositoriesWithContributedCommits"]
    followers = user["followers"]["totalCount"]

    # Simple rank calculation similar to github-readme-stats
    score = commits * 0.5 + prs * 2.0 + issues * 1.0 + stars * 2.0 + followers * 0.5
    if score >= 250:
        rank, pct = "A+", 0.85
    elif score >= 150:
        rank, pct = "A", 0.72
    elif score >= 90:
        rank, pct = "B+", 0.55
    elif score >= 50:
        rank, pct = "B", 0.40
    elif score >= 25:
        rank, pct = "C+", 0.25
    else:
        rank, pct = "C", 0.15

    return {
        "name": user.get("name") or username,
        "stars": stars,
        "commits": commits,
        "prs": prs,
        "issues": issues,
        "contributed_to": contributed_to,
        "rank": rank,
        "pct": pct,
    }


def render_svg(stats: dict[str, object]) -> str:
    name = html.escape(str(stats["name"]))
    circumference = 2 * 3.14159265 * 36
    dashoffset = circumference * (1 - float(stats["pct"]))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" role="img" aria-label="{name}'s GitHub Stats">
  <defs>
    <style>
      .bg {{ fill: #14161B; stroke: #262A33; stroke-width: 1; }}
      .title {{ fill: #9B8AE0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 18px; font-weight: 600; }}
      .stat {{ fill: #C3C8D4; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 600; }}
      .val {{ fill: #ECEEF2; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 700; }}
      .icon {{ fill: #9B8AE0; }}
      .ring-bg {{ fill: none; stroke: #262A33; stroke-width: 6; }}
      .ring-fg {{ fill: none; stroke: #9B8AE0; stroke-width: 6; stroke-linecap: round; transform: rotate(-90deg); transform-origin: 415px 110px; }}
      .rank {{ fill: #ECEEF2; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; font-size: 24px; font-weight: 800; text-anchor: middle; }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="494" height="194" rx="12" class="bg"/>
  <text x="25" y="36" class="title">{name}&apos;s GitHub Stats</text>

  <!-- Star -->
  <path class="icon" transform="translate(25, 53) scale(0.85)" d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"/>
  <text x="48" y="65" class="stat">Total Stars Earned:</text>
  <text x="255" y="65" class="val">{stats["stars"]}</text>

  <!-- Commits -->
  <path class="icon" transform="translate(25, 78) scale(0.85)" d="M1.643 3.143L.427 1.927A.25.25 0 0 0 0 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 0 0 0 .177-.427L2.715 4.215a6.5 6.5 0 1 1-1.18 4.458.75.75 0 1 0-1.493.154 8.001 8.001 0 1 0 1.6-5.684ZM7.75 4a.75.75 0 0 1 .75.75v2.992l2.028.812a.75.75 0 0 1-.557 1.392l-2.5-1A.75.75 0 0 1 7 8.25v-3.5A.75.75 0 0 1 7.75 4Z"/>
  <text x="48" y="90" class="stat">Total Commits (last year):</text>
  <text x="255" y="90" class="val">{stats["commits"]}</text>

  <!-- PRs -->
  <path class="icon" transform="translate(25, 103) scale(0.85)" d="M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z"/>
  <text x="48" y="115" class="stat">Total PRs:</text>
  <text x="255" y="115" class="val">{stats["prs"]}</text>

  <!-- Issues -->
  <path class="icon" transform="translate(25, 128) scale(0.85)" d="M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z"/>
  <text x="48" y="140" class="stat">Total Issues:</text>
  <text x="255" y="140" class="val">{stats["issues"]}</text>

  <!-- Contributed to -->
  <path class="icon" transform="translate(25, 153) scale(0.85)" d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/>
  <text x="48" y="165" class="stat">Contributed to (last year):</text>
  <text x="255" y="165" class="val">{stats["contributed_to"]}</text>

  <!-- Rank circle -->
  <circle cx="415" cy="110" r="36" class="ring-bg"/>
  <circle cx="415" cy="110" r="36" class="ring-fg" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dashoffset:.2f}"/>
  <text x="415" y="119" class="rank">{stats["rank"]}</text>
</svg>
"""


def main() -> None:
    token = os.environ.get("CONTRIB_TOKEN", "").strip()
    if not token:
        print("CONTRIB_TOKEN not set; skipping github-stats.svg update.")
        return

    stats = fetch_graphql_stats(USERNAME, token)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_svg(stats), encoding="utf-8")
    print(f"Updated {OUTPUT_PATH}: {stats}")


if __name__ == "__main__":
    main()
