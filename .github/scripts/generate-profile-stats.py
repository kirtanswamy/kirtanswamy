#!/usr/bin/env python3
"""Generate the compact, monochrome-green profile metrics SVG."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = "kirtanswamy"
TOKEN = os.environ.get("GH_TOKEN", "")
OUTPUT = Path("dist/profile-stats.svg")

QUERY = """
query ProfileMetrics($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    followers { totalCount }
    repositories(privacy: PUBLIC, affiliations: [OWNER], first: 1) { totalCount }
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { totalContributions }
      totalPullRequestContributions
    }
  }
}
"""


def fetch_metrics() -> dict[str, str]:
    metrics = {
        "contributions": "—",
        "followers": "—",
        "repos": "—",
        "pull_requests": "—",
    }

    if not TOKEN:
        raise RuntimeError("GH_TOKEN is not available")

    now = dt.datetime.now(dt.timezone.utc)
    start = now - dt.timedelta(days=365)
    payload = {
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": start.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "to": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        },
    }
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "kirtanswamy-profile-metrics",
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)

    if body.get("errors"):
        raise RuntimeError(f"GitHub GraphQL returned errors: {body['errors']}")

    user = (body.get("data") or {}).get("user")
    if not user:
        raise RuntimeError("GitHub did not return the requested public user")

    collection = user.get("contributionsCollection") or {}
    calendar = collection.get("contributionCalendar") or {}
    metrics["contributions"] = str(calendar.get("totalContributions", "—"))
    metrics["followers"] = str((user.get("followers") or {}).get("totalCount", "—"))
    metrics["repos"] = str((user.get("repositories") or {}).get("totalCount", "—"))
    metrics["pull_requests"] = str(collection.get("totalPullRequestContributions", "—"))
    return metrics


def render_svg(metrics: dict[str, str]) -> str:
    items = [
        ("CONTRIBUTIONS · 12 MONTHS", metrics["contributions"]),
        ("FOLLOWERS", metrics["followers"]),
        ("PUBLIC REPOSITORIES", metrics["repos"]),
        ("PULL REQUESTS · 12 MONTHS", metrics["pull_requests"]),
    ]

    width = 1040
    height = 88
    cell_width = 260
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        "<title id=\"title\">Kirtan Swamy GitHub profile metrics</title>",
        "<desc id=\"desc\">Automatically refreshed public GitHub contribution and profile statistics for the previous 12 months.</desc>",
        '<rect width="1040" height="88" rx="8" fill="#0d1117"/>',
    ]

    for index, (label, value) in enumerate(items):
        center = index * cell_width + cell_width / 2
        if index:
            x = index * cell_width
            parts.append(f'<path d="M{x} 17V71" stroke="#24352d" stroke-width="1"/>')
        parts.append(
            f'<text x="{center}" y="29" text-anchor="middle" fill="#8b949e" '
            'font-family="JetBrains Mono, SFMono-Regular, Consolas, monospace" '
            'font-size="11" letter-spacing=".5">'
            f'{html.escape(label)}</text>'
        )
        parts.append(
            f'<text x="{center}" y="60" text-anchor="middle" fill="#22c55e" '
            'font-family="JetBrains Mono, SFMono-Regular, Consolas, monospace" '
            'font-size="25" font-weight="700">'
            f'{html.escape(value)}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    try:
        metrics = fetch_metrics()
        print(f"Fetched live profile metrics: {metrics}")
    except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError, KeyError) as exc:
        # Keep the contribution animations deployable if the metrics API is unavailable.
        # Never substitute hard-coded counts or stale values.
        print(f"Could not fetch live GraphQL metrics: {exc}")
        metrics = {
            "contributions": "—",
            "followers": "—",
            "repos": "—",
            "pull_requests": "—",
        }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render_svg(metrics), encoding="utf-8")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
