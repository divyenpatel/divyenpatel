#!/usr/bin/env python3
"""Refresh the "Recent work" list in README.md with the latest merged pull requests.

Usage: python3 scripts/update_recent.py <login>

Only the text between the recent:start and recent:end markers is replaced, and
only public pull requests are listed. GITHUB_TOKEN is optional.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request

README = pathlib.Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- recent:start -->", "<!-- recent:end -->"
SHOW = 5
# Routine changes that say little about the work. Matched at the start of a title.
SKIP = re.compile(r"(bump|tag|cherry[- ]?pick|revert|\[?wip\b|address review)", re.I)


def fetch(login):
    query = f"author:{login} type:pr is:merged is:public -user:{login}"
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": query, "sort": "created", "order": "desc", "per_page": 100}
    )
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "update-recent"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)["items"]


def clean(title):
    title = re.sub(r"^[^\w\[(`\"']+", "", title)        # leading emoji
    title = re.sub(r"(\s*\(#\d+\))+$", "", title)       # trailing "(#123)"
    title = re.sub(r"\s+", " ", title).strip()
    title = title[:1].upper() + title[1:]
    return re.sub(r"([\\`*_\[\]<>|~])", r"\\\1", title)  # keep Markdown literal


def render(items):
    items = [i for i in items if not SKIP.match(clean(i["title"]).lstrip("\\"))]
    items.sort(key=lambda i: i["pull_request"]["merged_at"], reverse=True)
    lines = []
    for item in items[:SHOW]:
        repo = item["repository_url"].rsplit("/", 1)[1]
        merged = datetime.date.fromisoformat(item["pull_request"]["merged_at"][:10])
        lines.append(
            f"- [{clean(item['title'])}]({item['html_url']})"
            f"<br><sub>{repo}, {merged:%b} {merged.day}, {merged.year}</sub>"
        )
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    text = README.read_text()
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        sys.exit(f"README.md needs one {START} and one {END}, in that order")
    recent = render(fetch(sys.argv[1]))
    if not recent:
        sys.exit("GitHub returned no merged pull requests, so README.md was left alone")
    before, rest = text.split(START)
    after = rest.split(END)[1]
    updated = f"{before}{START}\n{recent}\n{END}{after}"
    if updated == text:
        print("No change.")
        return
    README.write_text(updated)
    print("Updated Recent work.")


if __name__ == "__main__":
    main()
