#!/usr/bin/env python3
"""Redraw years.svg from the yearly contribution counts in GitHub's GraphQL API.

Usage: GITHUB_TOKEN=... python3 scripts/update_years.py <login>

The file is left untouched when the counts have not changed, so the date in the
corner only moves when the numbers do.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.request

OUT = pathlib.Path(__file__).resolve().parent.parent / "years.svg"
TITLE = "Contributions, year by year"

INK, PAPER = "#1C1442", "#7FE8C3"
LEFT, RIGHT = 56, 1224          # ends of the curves
FIRST, LAST = 109.0, 1171.0     # centers of the first and last year
BASE, HEIGHT = 404.0, 250.0     # baseline, and height of the biggest year
STEPS = 30                      # thin curves under the bold one


def graphql(query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
            "User-Agent": "update-years",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors") or not (body.get("data") or {}).get("user"):
        sys.exit(f"GraphQL query failed: {body.get('errors') or body}")
    return body["data"]["user"]


def fetch_counts(login):
    """Return {year: contributions}, oldest first, with no gaps."""
    user = graphql(
        "query($login:String!){user(login:$login)"
        "{contributionsCollection{contributionYears}}}",
        login=login,
    )
    active = user["contributionsCollection"]["contributionYears"]
    if not active:
        sys.exit(f"No contribution years returned for {login}")
    years = range(min(active), max(active) + 1)
    fields = " ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{totalContributions}}"
        for y in years
    )
    user = graphql(f"query($login:String!){{user(login:$login){{{fields}}}}}", login=login)
    return {y: user[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years}


def curve(xs, heights, scale):
    ys = [BASE - h * scale for h in heights]
    path = f"M{LEFT} {BASE:.1f}C83 {BASE:.1f} 83 {ys[0]:.1f} {xs[0]:.1f} {ys[0]:.1f}"
    for x0, y0, x1, y1 in zip(xs, ys, xs[1:], ys[1:]):
        mid = (x0 + x1) / 2
        path += f"C{mid:.1f} {y0:.1f} {mid:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    return f"{path}L{RIGHT} {ys[-1]:.1f}"


def render(counts, date):
    years, values = list(counts), list(counts.values())
    gap = (LAST - FIRST) / max(len(years) - 1, 1)
    xs = [FIRST + i * gap for i in range(len(years))]
    peak = max(max(values), 1)
    heights = [HEIGHT * v / peak for v in values]

    thin = "".join(curve(xs, heights, k / STEPS) for k in range(STEPS))
    bold = curve(xs, heights, 1)
    labels = "".join(
        f'<text x="{x:.1f}" y="448" text-anchor="middle" font-size="32" font-weight="800">{v}</text>'
        f'<text x="{x:.1f}" y="480" text-anchor="middle" font-size="20">{y}</text>'
        for x, y, v in zip(xs, years, values)
    )
    summary = ", ".join(f"{y}: {v}" for y, v in counts.items())
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 520" role="img" '
        f'aria-label="Contributions per year: {summary}">'
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,'
        f"sans-serif;fill:{INK}}}</style>"
        f'<rect width="1280" height="520" rx="20" fill="{PAPER}"/>'
        f'<text x="56" y="96" font-size="52" font-weight="800" letter-spacing="-1.5">{TITLE}</text>'
        f'<text x="1224" y="92" text-anchor="end" font-size="22">{sum(values):,} in total, to {date}</text>'
        f'<path d="{thin}" fill="none" stroke="{INK}" stroke-opacity=".42"/>'
        f'<path d="{bold}" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>'
        f"{labels}</svg>\n"
    )


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    counts = fetch_counts(sys.argv[1])
    current = OUT.read_text() if OUT.exists() else ""
    shown = re.search(r", to (\w+ \d+, \d{4})</text>", current)
    if shown and render(counts, shown[1]) == current:
        print("No change.")
        return
    today = datetime.datetime.now(datetime.timezone.utc)
    OUT.write_text(render(counts, f"{today:%B} {today.day}, {today.year}"))
    print("Redrew years.svg:", counts)


if __name__ == "__main__":
    main()
