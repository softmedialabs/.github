#!/usr/bin/env python3
"""Sync public Softmedia Labs repositories into the organization profile README."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

ORG = os.environ.get("GITHUB_ORG", "softmedialabs")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = os.environ.get("README_PATH", "profile/README.md")
MAX_REPOS = 6
MARKER = "AUTO-ORG-REPOS"


def github_get(path: str) -> list | dict:
    request = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{ORG}-profile-readme-sync",
            "X-GitHub-Api-Version": "2022-11-28",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def clean_markdown(text: str | None, max_length: int = 85) -> str:
    if not text:
        return ""
    cleaned = " ".join(text.split()).replace("|", "\\|")
    if len(cleaned) > max_length:
        return cleaned[: max_length - 1].rstrip() + "…"
    return cleaned


def build_repositories_list() -> str:
    repos = github_get(
        f"/orgs/{ORG}/repos?type=public&sort=pushed&direction=desc&per_page=100"
    )
    if not isinstance(repos, list):
        raise RuntimeError("GitHub API did not return a repository list")

    selected = [
        repo
        for repo in repos
        if not repo.get("private")
        and not repo.get("fork")
        and not repo.get("archived")
        and repo.get("name", "").lower() != ".github"
    ][:MAX_REPOS]

    if not selected:
        return "- _No public repositories to show yet._"

    lines: list[str] = []
    for repo in selected:
        name = repo["name"]
        full_name = repo["full_name"]
        url = repo["html_url"]
        language = repo.get("language")
        description = clean_markdown(repo.get("description"))
        details = [part for part in (f"`{language}`" if language else "", description) if part]
        suffix = f" — {' · '.join(details)}" if details else ""
        badge = (
            f"[![stars](https://img.shields.io/github/stars/{full_name}"
            f"?style=flat&color=0D1117)]({url})"
        )
        lines.append(f"- **[{name}]({url})** {badge}{suffix}")

    return "\n".join(lines)


def replace_section(content: str, replacement: str) -> str:
    pattern = re.compile(
        rf"(<!-- {MARKER}:START -->)(.*?)(<!-- {MARKER}:END -->)",
        re.DOTALL,
    )
    if not pattern.search(content):
        raise RuntimeError(f"README is missing {MARKER} markers")
    return pattern.sub(
        lambda match: f"{match.group(1)}\n{replacement}\n{match.group(3)}",
        content,
        count=1,
    )


def main() -> None:
    with open(README_PATH, encoding="utf-8") as readme:
        original = readme.read()

    updated = replace_section(original, build_repositories_list())
    if updated == original:
        print("No repository changes detected; skipping update.")
        return

    with open(README_PATH, "w", encoding="utf-8") as readme:
        readme.write(updated)
    print("Organization profile README updated.")


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, RuntimeError) as error:
        raise SystemExit(f"README sync failed: {error}") from error
