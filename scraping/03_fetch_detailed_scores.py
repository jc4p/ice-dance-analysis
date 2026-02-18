"""Fetch detailed per-judge scores (elements, GOE, PCS components) for all events.

Enhanced version of 02_fetch_scores.py that extracts the full scoring breakdown:
- Per-element GOE from each judge
- Per-PCS-component scores from each judge
- Judge Total PCS Tally
- Judge TSS Tally (same as 02)

Usage:
    python scraping/03_fetch_detailed_scores.py data/2526_events.json
    python scraping/03_fetch_detailed_scores.py data/2526_events.json --first-only
    python scraping/03_fetch_detailed_scores.py data/2526_events.json --sample 3
    python scraping/03_fetch_detailed_scores.py data/2526_events.json --dry-run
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


def strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).strip()


def parse_rank_score(text: str) -> dict | None:
    """Parse a 'rank score' pair like '2  9.25' or '1 37.24'."""
    m = re.match(r"(\d+)\s+([\d.]+)", text.strip())
    if m:
        return {"rank": int(m.group(1)), "score": float(m.group(2))}
    return None


def parse_elements(table_html: str, judges: list[dict]) -> list[dict]:
    """Parse element/GOE table. Returns list of element dicts."""
    rows = re.findall(r'<tr class="elrow[^"]*">(.*?)</tr>', table_html, re.DOTALL)
    n_judges = len(judges)
    elements = []

    for row in rows:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
        # Structure: [number, element_name, _, base_value, _, goe_total_mean, j1..jN, score]
        # Minimum expected: 6 fixed + n_judges + 1 score = 7 + n_judges
        if len(tds) < 7 + n_judges:
            continue

        el_name = strip_html(tds[1])
        base_value_str = strip_html(tds[3])

        try:
            base_value = float(base_value_str)
        except ValueError:
            continue

        # Judge GOE values are in tds[6] through tds[6 + n_judges - 1]
        goe = {}
        for j in range(n_judges):
            cell = strip_html(tds[6 + j])
            try:
                goe[judges[j]["slug"]] = int(cell)
            except ValueError:
                pass

        if goe:
            elements.append({
                "name": el_name,
                "base_value": base_value,
                "goe": goe,
            })

    return elements


def parse_pcs_table(table_html: str, judges: list[dict]) -> tuple[dict, dict]:
    """Parse PCS component table. Returns (pcs_components, pcs_tally) dicts.

    pcs_components: {judge_slug: {component_key: score}}
    pcs_tally: {judge_slug: {rank, score}}
    """
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", table_html, re.DOTALL)
    n_judges = len(judges)

    # Component name -> key mapping
    component_keys = {
        "Composition": "composition",
        "Presentation": "presentation",
        "Skating Skills": "skating_skills",
        "Rhythm": "rhythm",
        "Transitions": "transitions",
        "Performance": "performance",
        "Interpretation": "interpretation",
    }

    pcs_components = {j["slug"]: {} for j in judges}
    pcs_tally = {}

    for row in rows:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
        if not tds:
            continue

        first_cell = strip_html(tds[0])

        # Check if this is a component row
        comp_key = component_keys.get(first_cell)
        if comp_key and len(tds) >= 2 + n_judges + 1:
            # tds: [component_name, factor, j1..jN, score]
            for j in range(n_judges):
                cell = strip_html(tds[2 + j])
                # Parse "rank  score" pair, we only want the score
                m = re.match(r"\d+\s+([\d.]+)", cell)
                if m:
                    pcs_components[judges[j]["slug"]][comp_key] = float(m.group(1))

        # Check if this is the PCS tally row
        elif "Judge Total PCS Tally" in strip_html("".join(tds[:6])):
            # Tally row has colspan=6 for the label, then judge cells
            # Find cells with tcell class
            tcells = re.findall(r'<td[^>]*class="[^"]*tcell[^"]*"[^>]*>(.*?)</td>', row, re.DOTALL)
            for j, cell_html in enumerate(tcells):
                if j >= n_judges:
                    break
                cell = strip_html(cell_html)
                parsed = parse_rank_score(cell)
                if parsed:
                    pcs_tally[judges[j]["slug"]] = parsed

    return pcs_components, pcs_tally


def parse_tss_tally(row_html: str, judges: list[dict]) -> dict:
    """Parse a Judge TSS Tally row. Returns {judge_slug: {rank, score}}."""
    tcells = re.findall(r'<td[^>]*class="[^"]*tcell[^"]*"[^>]*>(.*?)</td>', row_html, re.DOTALL)
    tally = {}
    for j, cell_html in enumerate(tcells):
        if j >= len(judges):
            break
        cell = strip_html(cell_html)
        parsed = parse_rank_score(cell)
        if parsed:
            tally[judges[j]["slug"]] = parsed
    return tally


def parse_segment(html: str, segment: str) -> dict | None:
    """Parse a RD or FD page. Returns judges, skaters with full detail."""
    judges = parse_judges(html)
    if not judges:
        return None

    # Find skater links (country, slug, total_score)
    skater_links = re.findall(
        rf'<a[^>]*href="https://skatingscores\.com/\d{{4}}/\w+/\w+/dance/i/{segment}/(\w+)/([^/]+)/"[^>]*>(\d+\.\d+)</a>',
        html,
    )

    # Find all element tables (tes-tab)
    element_tables = [
        m.start()
        for m in re.finditer(r'<table[^>]*class="tes-tab ptab ptab2 hov-tab"', html)
    ]

    # Find all PCS component tables (ptab ptab2 hov-tab, but NOT tes-tab and NOT paneltab)
    pcs_tables = []
    for m in re.finditer(r'<table[^>]*class="ptab ptab2 hov-tab"', html):
        # Exclude if preceded by "tes-tab" in the class
        start = m.start()
        tag = html[start : html.find(">", start) + 1]
        if "tes-tab" not in tag and "paneltab" not in tag:
            pcs_tables.append(start)

    # Find all TSS Tally rows
    tss_rows = list(re.finditer(r"Judge TSS Tally.*?</tr>", html, re.DOTALL))

    n_skaters = len(skater_links)
    if len(element_tables) != n_skaters:
        print(f"    WARNING: {n_skaters} skaters vs {len(element_tables)} element tables")
    if len(pcs_tables) != n_skaters:
        print(f"    WARNING: {n_skaters} skaters vs {len(pcs_tables)} PCS tables")
    if len(tss_rows) != n_skaters:
        print(f"    WARNING: {n_skaters} skaters vs {len(tss_rows)} TSS rows")

    skaters = []
    for i, (country, slug, total_score) in enumerate(skater_links):
        skater = {
            "country": country.upper(),
            "slug": slug,
            "total_score": float(total_score),
            "judge_scores": {},
            "pcs_components": {},
            "pcs_tally": {},
            "elements": [],
        }

        # Parse elements
        if i < len(element_tables):
            table_start = element_tables[i]
            table_end = html.find("</table>", table_start) + len("</table>")
            skater["elements"] = parse_elements(html[table_start:table_end], judges)

        # Parse PCS components and PCS tally
        if i < len(pcs_tables):
            table_start = pcs_tables[i]
            table_end = html.find("</table>", table_start) + len("</table>")
            pcs_components, pcs_tally = parse_pcs_table(html[table_start:table_end], judges)
            skater["pcs_components"] = pcs_components
            skater["pcs_tally"] = pcs_tally

        # Parse TSS tally
        if i < len(tss_rows):
            skater["judge_scores"] = parse_tss_tally(tss_rows[i].group(), judges)

        skaters.append(skater)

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
            n_skaters = len(parsed["skaters"])
            n_elements = sum(len(s["elements"]) for s in parsed["skaters"])
            print(f"      {len(parsed['judges'])} judges, {n_skaters} skaters, {n_elements} elements")
        else:
            print(f"      Failed to parse")

    return result


def main():
    parser = argparse.ArgumentParser(description="Fetch detailed per-judge scores for season events")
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

        if i < len(events) - 1:
            time.sleep(1)

    # Save
    stem = Path(args.events_file).stem
    season = stem.split("_")[0]
    out_path = Path("data") / f"{season}_detailed_scores.json"
    out_path.write_text(json.dumps(results, indent=2))
    print(f"\nSaved {len(results)} events to {out_path}")

    # Summary
    total_skaters = sum(
        len(seg["skaters"])
        for r in results
        for seg in r["segments"].values()
    )
    total_segments = sum(len(r["segments"]) for r in results)
    total_elements = sum(
        len(s["elements"])
        for r in results
        for seg in r["segments"].values()
        for s in seg["skaters"]
    )
    print(f"  {total_segments} segments, {total_skaters} skater entries, {total_elements} elements")


if __name__ == "__main__":
    main()
