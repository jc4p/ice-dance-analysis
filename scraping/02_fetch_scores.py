"""Fetch per-judge scores for all events in a season events JSON file.

Reads the output of 01_fetch_season_events.py and scrapes each RD/FD page
to extract judges, skaters, and per-judge TSS tallies.

Usage:
    python src/02_fetch_scores.py data/2526_events.json
    python src/02_fetch_scores.py data/2526_events.json --first-only
    python src/02_fetch_scores.py data/2526_events.json --sample 3
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

FIRECRAWL_API_KEY = os.environ["FIRECRAWL_API_KEY"]
FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"


def scrape_html(url: str) -> str | None:
    try:
        resp = httpx.post(
            FIRECRAWL_SCRAPE_URL,
            headers={
                "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
                "Content-Type": "application/json",
            },
            json={"url": url, "formats": ["html"]},
            timeout=90,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            print(f"    Firecrawl error: {data.get('error')}")
            return None
        return data["data"]["html"]
    except Exception as e:
        print(f"    Failed to scrape {url}: {e}")
        return None


def parse_judges(html: str) -> list[dict]:
    """Extract ordered list of judges from panel links."""
    pattern = re.compile(
        r'<a[^>]*href="https://skatingscores\.com/\d{4}/\w+/\w+/dance/i/panel/(\w+)/(\w+)/"[^>]*title="([^"]+)"'
    )
    judges = []
    seen = set()
    for m in pattern.finditer(html):
        country, slug, name = m.groups()
        key = (country, slug)
        if key not in seen:
            seen.add(key)
            judges.append({"name": name, "country": country.upper(), "slug": slug})
    return judges


def parse_segment(html: str, segment: str) -> dict | None:
    """Parse a RD or FD page. Returns judges, skaters, and per-judge scores."""
    judges = parse_judges(html)
    if not judges:
        return None

    # segment is "short" or "long" — used in the score link URL pattern
    skater_links = re.findall(
        rf'<a[^>]*href="https://skatingscores\.com/\d{{4}}/\w+/\w+/dance/i/{segment}/(\w+)/([^/]+)/"[^>]*>(\d+\.\d+)</a>',
        html,
    )
    tss_rows = re.findall(r"Judge TSS Tally.*?</tr>", html, re.DOTALL)

    if len(skater_links) != len(tss_rows):
        print(f"    WARNING: {len(skater_links)} skaters vs {len(tss_rows)} TSS rows")
        return None

    skaters = []
    for (country, slug, total_score), tss_row in zip(skater_links, tss_rows):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tss_row, re.DOTALL)
        judge_scores = []
        for td in tds:
            clean = re.sub(r"<[^>]+>", "", td).strip()
            m = re.match(r"(\d+)\s+([\d.]+)", clean)
            if m:
                judge_scores.append({
                    "rank": int(m.group(1)),
                    "score": float(m.group(2)),
                })

        if len(judge_scores) != len(judges):
            print(f"    WARNING: {slug} has {len(judge_scores)} scores for {len(judges)} judges")
            continue

        skaters.append({
            "country": country.upper(),
            "slug": slug,
            "total_score": float(total_score),
            "judge_scores": {
                judges[j]["slug"]: judge_scores[j]
                for j in range(len(judges))
            },
        })

    return {"judges": judges, "skaters": skaters}


def process_event(event: dict) -> dict:
    """Scrape RD and FD pages for a single event, return combined result."""
    result = {
        "name": event["name"],
        "category": event["category"],
        "season": event["season"],
        "competition": event["competition"],
        "level": event["level"],
        "date": event["date"],
        "segments": {},
    }

    segments = [
        ("rhythm_dance", event.get("rhythm_dance_url"), "short"),
        ("free_dance", event.get("free_dance_url"), "long"),
    ]

    for seg_name, url, url_segment in segments:
        if not url:
            print(f"    No {seg_name} URL, skipping")
            continue

        print(f"    Scraping {seg_name} ...")
        html = scrape_html(url)
        if not html:
            continue

        parsed = parse_segment(html, url_segment)
        if parsed:
            result["segments"][seg_name] = {
                "url": url,
                "judges": parsed["judges"],
                "skaters": parsed["skaters"],
            }
            print(f"      {len(parsed['judges'])} judges, {len(parsed['skaters'])} skaters")
        else:
            print(f"      Failed to parse")

    return result


def main():
    parser = argparse.ArgumentParser(description="Fetch per-judge scores for season events")
    parser.add_argument("events_file", help="Path to events JSON from 01_fetch_season_events.py")
    parser.add_argument("--first-only", action="store_true", help="Process only first event")
    parser.add_argument("--sample", type=int, help="Process N events")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be scraped")
    args = parser.parse_args()

    events = json.loads(Path(args.events_file).read_text())

    if args.first_only:
        events = events[:1]
    elif args.sample:
        events = events[: args.sample]

    if args.dry_run:
        for e in events:
            print(f"  {e['name']}")
            print(f"    RD: {e.get('rhythm_dance_url', 'MISSING')}")
            print(f"    FD: {e.get('free_dance_url', 'MISSING')}")
        print(f"\nWould scrape {len(events)} events ({len(events) * 2} pages)")
        return

    print(f"Processing {len(events)} events ...\n")
    results = []

    for i, event in enumerate(events):
        print(f"[{i+1}/{len(events)}] {event['name']}")
        result = process_event(event)
        results.append(result)

        # Rate limit: be polite
        if i < len(events) - 1:
            time.sleep(1)

    # Save
    stem = Path(args.events_file).stem  # e.g. "2526_events"
    season = stem.split("_")[0]
    out_path = Path("data") / f"{season}_scores.json"
    out_path.write_text(json.dumps(results, indent=2))
    print(f"\nSaved {len(results)} events to {out_path}")

    # Summary
    total_skaters = sum(
        len(seg["skaters"])
        for r in results
        for seg in r["segments"].values()
    )
    total_segments = sum(len(r["segments"]) for r in results)
    print(f"  {total_segments} segments scraped, {total_skaters} skater-segment entries")


if __name__ == "__main__":
    main()
