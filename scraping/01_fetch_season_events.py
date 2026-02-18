"""Fetch all ice dance events for a season from SkatingScores.

Scrapes GP series, ISU Championships, and Olympics pages to find
every event with ice dance, then outputs structured JSON with
rhythm dance, free dance, and panel URLs.

Usage:
    python src/01_fetch_season_events.py 2526
    python src/01_fetch_season_events.py 2526 --dry-run
    python src/01_fetch_season_events.py 2425 2526 --dry-run
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

FIRECRAWL_API_KEY = os.environ["FIRECRAWL_API_KEY"]
FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"
BASE = "https://skatingscores.com"

LEVEL_NAMES = {"sr": "Senior", "jr": "Junior", "nov": "Novice"}


def season_label(code: str) -> str:
    y1 = int("20" + code[:2]) if int(code[:2]) < 50 else int("19" + code[:2])
    y2 = int("20" + code[2:]) if int(code[2:]) < 50 else int("19" + code[2:])
    return f"{y1}-{str(y2)[-2:]}"


def scrape_html(url: str) -> str:
    resp = httpx.post(
        FIRECRAWL_SCRAPE_URL,
        headers={
            "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"url": url, "formats": ["html"]},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"Firecrawl error: {data.get('error')}")
    return data["data"]["html"]


def parse_events_table(html: str, category: str) -> list[dict]:
    """Parse the SkatingScores events table, returning events that have dance."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.DOTALL)
    events = []

    for row in rows:
        # Match event link: <td><a href="https://skatingscores.com/2526/gpfra/">GP de France</a></td>
        event_match = re.search(
            r'<td><a href="(https://skatingscores\.com/(\d{4})/(\w+)/)">(.*?)</a></td>',
            row,
        )
        if not event_match:
            continue

        event_url = event_match.group(1)
        season = event_match.group(2)
        comp_code = event_match.group(3)
        event_name = event_match.group(4)

        # Dance columns: S, J, N
        dance_cells = re.findall(r'<td class="c dance">(.*?)</td>', row)
        levels = []
        level_keys = ["sr", "jr", "nov"]
        for i, cell in enumerate(dance_cells):
            if "x" in cell and i < len(level_keys):
                levels.append(level_keys[i])

        if not levels:
            continue

        # Date
        date_str = ""
        date_match = re.search(
            r'>(\w{3})</a>\s*([\d]+,\s*\d{4})', row
        )
        if date_match:
            date_str = f"{date_match.group(1)} {date_match.group(2)}"

        for level in levels:
            base = f"{event_url}{level}/dance/"
            events.append({
                "name": f"{event_name} {LEVEL_NAMES[level]} Ice Dance",
                "category": category,
                "season": season,
                "competition": comp_code,
                "level": level,
                "date": date_str,
                "event_url": event_url,
                "rhythm_dance_url": f"{base}short/",
                "free_dance_url": f"{base}long/",
                "panel_url": f"{base}panel/",
            })

    return events


def fetch_season(season: str) -> list[dict]:
    sources = [
        (f"{BASE}/{season}/gp/", "Grand Prix"),
        (f"{BASE}/{season}/champ/", "Championship"),
        (f"{BASE}/{season}/isu/", "ISU Calendar"),  # for Olympics
    ]

    all_events = []
    seen_keys = set()

    for url, category in sources:
        print(f"  Scraping {url} ...")
        html = scrape_html(url)
        events = parse_events_table(html, category)

        for event in events:
            # From /isu/, only keep Olympic events (GP and champs already covered)
            if category == "ISU Calendar":
                is_olympic = "olympic" in event["name"].lower() or event["competition"] == "oly"
                if not is_olympic:
                    continue
                event["category"] = "Olympics"

            key = (event["season"], event["competition"], event["level"])
            if key not in seen_keys:
                seen_keys.add(key)
                all_events.append(event)

    # Sort by date string (good enough since format is "Mon DD, YYYY")
    month_order = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }

    def sort_key(e):
        d = e.get("date", "")
        m = re.match(r"(\w{3})\s+(\d+),\s*(\d{4})", d)
        if m:
            return (int(m.group(3)), month_order.get(m.group(1), 0), int(m.group(2)))
        return (9999, 0, 0)

    all_events.sort(key=sort_key)
    return all_events


def main():
    parser = argparse.ArgumentParser(description="Fetch ice dance events for a season")
    parser.add_argument("seasons", nargs="+", help="Season codes (e.g. 2526)")
    parser.add_argument("--dry-run", action="store_true", help="Print results, don't save")
    args = parser.parse_args()

    for season in args.seasons:
        assert re.match(r"^\d{4}$", season), f"Invalid season code: {season}"
        print(f"Fetching {season_label(season)} season ...")
        events = fetch_season(season)
        print(f"  Found {len(events)} dance events")

        if args.dry_run:
            for e in events:
                print(f"  [{e['category']}] {e['name']} ({e['date']})")
            continue

        out_path = Path("data") / f"{season}_events.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(events, indent=2))
        print(f"  Saved to {out_path}")


if __name__ == "__main__":
    main()
