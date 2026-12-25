"""Refresh the public repository list between the README markers."""

import argparse
import html
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


START = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"
README = Path(__file__).resolve().parents[1] / "README.md"


def fetch_projects(owner):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-project-list"}
    token = os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    endpoint = f"https://api.github.com/users/{quote(owner, safe='')}/repos"
    projects = {}
    page = 1
    while True:
        query = urlencode(
            {"type": "owner", "sort": "created", "direction": "desc", "per_page": 100, "page": page}
        )
        request = Request(f"{endpoint}?{query}", headers=headers)
        with urlopen(request, timeout=30) as response:
            repositories = json.load(response)
            has_next_page = 'rel="next"' in response.headers.get("Link", "")

        for repository in repositories:
            if repository["private"] or repository["fork"]:
                continue
            if repository["name"].casefold() == owner.casefold():
                continue
            projects[repository["id"]] = repository

        if not has_next_page:
            return sorted(
                projects.values(),
                key=lambda repo: (repo["created_at"], repo["id"]),
                reverse=True,
            )
        page += 1


def markdown_text(value):
    text = html.escape(" ".join(value.split()), quote=False)
    return re.sub(r"([\\`*_{}\[\]()#!|~])", r"\\\1", text)


def render_projects(owner, projects):
    if not projects:
        return "公开项目发布后会显示在这里。"

    rows = ["| 项目 | 简介 |", "| --- | --- |"]
    for project in projects:
        name = project["name"]
        url = f"https://github.com/{quote(owner, safe='')}/{quote(name, safe='')}"
        description = markdown_text(project["description"] or "详见项目主页。")
        rows.append(f"| **[{markdown_text(name)}]({url})** | {description} |")
    return "\n".join(rows)


def update_readme(source, projects_section):
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError("README must contain exactly one pair of project-list markers")
    before, _, remainder = source.partition(START)
    _, end, after = remainder.partition(END)
    if not end:
        raise ValueError("Project-list markers are out of order")
    return f"{before}{START}\n\n{projects_section}\n\n{END}{after}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner", help="GitHub username")
    owner = parser.parse_args().owner

    source = README.read_text(encoding="utf-8")
    projects = fetch_projects(owner)
    updated = update_readme(source, render_projects(owner, projects))
    if updated != source:
        README.write_text(updated, encoding="utf-8", newline="\n")
    print(f"{len(projects)} public project(s). README {'updated' if updated != source else 'unchanged'}.")


if __name__ == "__main__":
    main()
