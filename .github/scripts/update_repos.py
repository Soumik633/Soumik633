"""Sync public repositories section in README.md with a collapsible dropdown."""

from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Soumik633")
README_PATH = Path(__file__).resolve().parents[2] / "README.md"
START_MARKER = "<!-- PUBLIC_REPOS_START -->"
END_MARKER = "<!-- PUBLIC_REPOS_END -->"

KNOWN_DEMOS = {
    "Soumik_Portfolio": "https://soumikpalportfolio.netlify.app/",
    "Quantix-Pro-Scientific-Calculator": "https://quantixbysoumik.netlify.app/",
    "GitHub-User-Finder": "https://githubuserfinderbysoumik.netlify.app/",
    "Greenomics-Webpage": "https://greenomics-webpage.onrender.com",
}

KNOWN_TITLES = {
    "EduPulse-Pro-Smart-Class-AI-Sync": "EduPulse Pro — Smart Class AI Sync",
    "QR-Forge-Create-Beautiful-QR-Codes-Instantly": "QR Forge",
    "Greenomics-Webpage": "Greenomics",
    "Beginner-Level-Personal-Portfolio-Website": "Beginner Level Personal Portfolio",
}


def format_title(repo_name: str) -> str:
    if repo_name in KNOWN_TITLES:
        return KNOWN_TITLES[repo_name]
    return repo_name.replace("-", " ").replace("_", " ")


def fetch_via_api(username: str, token: str) -> list[dict[str, str]]:
    headers = {
        "User-Agent": "GitHub-Profile-Repo-Sync",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    repos: list[dict[str, str]] = []
    page = 1
    while True:
        url = f"https://api.github.com/users/{username}/repos?type=public&sort=pushed&per_page=100&page={page}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        if not batch:
            break
        for r in batch:
            if r.get("private") or r.get("name", "").lower() == username.lower():
                continue
            name = r["name"]
            repos.append(
                {
                    "name": name,
                    "title": format_title(name),
                    "url": r["html_url"],
                    "description": (r.get("description") or "").strip(),
                    "language": (r.get("language") or "").strip(),
                    "homepage": (r.get("homepage") or KNOWN_DEMOS.get(name, "")).strip(),
                }
            )
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_via_html(username: str) -> list[dict[str, str]]:
    repos: list[dict[str, str]] = []
    page = 1
    while True:
        url = f"https://github.com/{username}?page={page}&tab=repositories"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8")

        items = re.findall(
            r'<li[^>]*class="col-12[^"]*public[^"]*"[^>]*>(.*?)</li>', body, re.S
        )
        if not items:
            break

        for item in items:
            href_m = re.search(rf'href="(/{username}/[^"]+)"', item, re.I)
            if not href_m:
                continue
            name = href_m.group(1).split("/")[-1]
            if name.lower() == username.lower():
                continue
            desc_m = re.search(r'itemprop="description"[^>]*>(.*?)</p>', item, re.S)
            lang_m = re.search(r'itemprop="programmingLanguage">([^<]+)<', item)
            desc = (
                html.unescape(re.sub(r"\s+", " ", desc_m.group(1)).strip())
                if desc_m
                else ""
            )
            lang = lang_m.group(1).strip() if lang_m else ""
            repos.append(
                {
                    "name": name,
                    "title": format_title(name),
                    "url": f"https://github.com/{username}/{name}",
                    "description": desc,
                    "language": lang,
                    "homepage": KNOWN_DEMOS.get(name, ""),
                }
            )

        if f"page={page + 1}&amp;tab=repositories" not in body:
            break
        page += 1
    return repos


def render_cell(repo: dict[str, str]) -> str:
    title = html.escape(repo["title"])
    url = html.escape(repo["url"])
    desc = html.escape(repo["description"] or "Public repository.")
    lang_html = (
        f"<p><code>{html.escape(repo['language'])}</code></p>"
        if repo["language"]
        else ""
    )
    links = f'<a href="{url}">Repository</a>'
    if repo["homepage"]:
        demo_url = html.escape(repo["homepage"])
        links += f' &nbsp;·&nbsp; <a href="{demo_url}">Live demo</a>'

    lines = [
        '    <td width="50%" valign="top">',
        f'      <h3><a href="{url}">{title}</a></h3>',
        f"      <p>{desc}</p>",
    ]
    if lang_html:
        lines.append(f"      {lang_html}")
    lines.append(f"      <p>{links}</p>")
    lines.append("    </td>")
    return "\n".join(lines)


def render_table(repos: list[dict[str, str]]) -> str:
    rows = ["<table>"]
    for i in range(0, len(repos), 2):
        rows.append("  <tr>")
        rows.append(render_cell(repos[i]))
        if i + 1 < len(repos):
            rows.append(render_cell(repos[i + 1]))
        else:
            rows.append('    <td width="50%" valign="top"></td>')
        rows.append("  </tr>")
    rows.append("</table>")
    return "\n".join(rows)


def render_section(repos: list[dict[str, str]]) -> str:
    featured = repos[:4]
    rest = repos[4:]
    parts = [
        START_MARKER,
        render_table(featured),
    ]
    if rest:
        parts.extend(
            [
                "",
                "<details>",
                f"  <summary><strong>Show all {len(repos)} public repositories ({len(rest)} more)</strong></summary>",
                "",
                render_table(rest),
                "",
                "</details>",
            ]
        )
    parts.append(END_MARKER)
    return "\n".join(parts)


def main() -> None:
    token = (
        os.environ.get("CONTRIB_TOKEN", "").strip()
        or os.environ.get("GITHUB_TOKEN", "").strip()
    )
    try:
        repos = fetch_via_api(USERNAME, token)
    except (urllib.error.URLError, urllib.error.HTTPError):
        repos = fetch_via_html(USERNAME)

    if not repos:
        raise RuntimeError("No public repositories found; aborting README update.")

    content = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.S
    )
    if not pattern.search(content):
        raise RuntimeError("Public repo markers not found in README.md.")

    updated = pattern.sub(render_section(repos), content, count=1)
    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")
        print(f"Updated {README_PATH} with {len(repos)} public repositories.")
    else:
        print(f"README.md already up to date ({len(repos)} public repositories).")


if __name__ == "__main__":
    main()
