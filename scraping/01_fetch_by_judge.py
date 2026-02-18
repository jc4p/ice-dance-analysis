"""Fetch all ice dance events judged by a given official from SkatingScores.

Usage:
    python src/01_fetch_by_judge.py https://skatingscores.com/fra/official/jezabel_dabouis/
    python src/01_fetch_by_judge.py https://skatingscores.com/fra/official/jezabel_dabouis/ --dry-run
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

load_dotenv()

FIRECRAWL_API_KEY = os.environ["FIRECRAWL_API_KEY"]
FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"

# Season code -> year string (first year of season)
# e.g. "2526" -> "2025-26", "1819" -> "2018-19"
def season_label(code: str) -> str:
    y1 = int("20" + code[:2]) if int(code[:2]) < 50 else int("19" + code[:2])
    return str(y1)


COMP_NAMES = {
    "oly": "Olympics",
    "wc": "Worlds",
    "ec": "Europeans",
    "4cc": "Four Continents",
    "wtt": "World Team Trophy",
    "gpf": "Grand Prix Final",
    "jgpf": "Junior Grand Prix Final",
    "wjc": "Junior Worlds",
    # GP events by country code
    "gpusa": "GP USA",
    "gpcan": "GP Canada",
    "gpfra": "GP France",
    "gprus": "GP Russia",
    "gpchn": "GP China",
    "gpjpn": "GP Japan",
    "gpgbr": "GP Great Britain",
    "gpfin": "GP Finland",
    "gpita": "GP Italy",
    "gpger": "GP Germany",
    "gpesp": "GP Spain",
    # JGP events
    "jgpfra": "JGP France",
    "jgpsvk": "JGP Slovakia",
    "jgpslo": "JGP Slovenia",
    "jgppol": "JGP Poland",
    "jgpblr": "JGP Belarus",
    "jgpcze": "JGP Czech Republic",
    "jgpned": "JGP Netherlands",
    "jgptha": "JGP Thailand",
    # Other
    "atmcla": "Autumn Classic",
    "natfra": "French Nationals",
    "maspat": "Master de Patinage",
}

LEVEL_NAMES = {"sr": "Senior", "jr": "Junior", "nov": "Novice"}

SEGMENT_NAMES = {"short": "Rhythm Dance", "long": "Free Dance"}


def event_name(season: str, comp: str, level: str) -> str:
    year = season_label(season)
    comp_name = COMP_NAMES.get(comp, comp.upper())
    level_name = LEVEL_NAMES.get(level, level)
    return f"{year} {comp_name} {level_name} Ice Dance"


def fetch_links(judge_url: str) -> list[str]:
    resp = httpx.post(
        FIRECRAWL_SCRAPE_URL,
        headers={
            "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"url": judge_url, "formats": ["links"]},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"Firecrawl error: {data.get('error')}")
    return data["data"]["links"]


def group_events(links: list[str]) -> list[dict]:
    # Pattern: /SSSS/COMP/LEVEL/dance/(short|long|i/panel)/
    pattern = re.compile(
        r"https://skatingscores\.com/(\d{4})/(\w+)/(\w+)/dance/(short|long|i/panel)/"
    )

    events: dict[str, dict] = {}
    for url in links:
        m = pattern.match(url)
        if not m:
            continue
        season, comp, level, segment = m.groups()
        key = f"{season}/{comp}/{level}"
        if key not in events:
            events[key] = {
                "name": event_name(season, comp, level),
                "season": season,
                "competition": comp,
                "level": level,
            }
        if segment == "short":
            events[key]["rhythm_dance_url"] = url
        elif segment == "long":
            events[key]["free_dance_url"] = url
        elif segment == "i/panel":
            events[key]["panel_url"] = url

    # Sort by season descending, then comp name
    result = sorted(events.values(), key=lambda e: e["season"], reverse=True)
    return result


def judge_slug(judge_url: str) -> str:
    parts = urlparse(judge_url).path.strip("/").split("/")
    # e.g. ["fra", "official", "jezabel_dabouis"]
    return parts[-1] if parts else "unknown"


def main():
    parser = argparse.ArgumentParser(description="Fetch events for a skating judge")
    parser.add_argument("judge_url", help="SkatingScores judge URL")
    parser.add_argument("--dry-run", action="store_true", help="Print results, don't save")
    args = parser.parse_args()

    print(f"Fetching links from {args.judge_url} ...")
    links = fetch_links(args.judge_url)
    print(f"  Got {len(links)} total links")

    events = group_events(links)
    print(f"  Found {len(events)} events with score data")

    if args.dry_run:
        for e in events:
            print(f"  {e['name']}")
            for k in ("rhythm_dance_url", "free_dance_url", "panel_url"):
                print(f"    {k}: {e.get(k, 'MISSING')}")
        return

    slug = judge_slug(args.judge_url)
    out_path = Path("data") / f"{slug}_events.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(events, indent=2))
    print(f"  Saved to {out_path}")


if __name__ == "__main__":
    main()
