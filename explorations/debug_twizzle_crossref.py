#!/usr/bin/env python3
"""Cross-reference twizzle GOE for FBG's free dance across events,
focusing on repeat judges who appeared at 2+ events."""

import json
from collections import defaultdict
from datetime import datetime

SKATER = "laurence_fournier_beaudry_guillaume_cizeron"
DATA_PATH = "data/2526_detailed_scores.json"
OLYMPICS_COMP = "oly"


def load_data():
    with open(DATA_PATH) as f:
        return json.load(f)


def find_twizzle_goe(events):
    """For each event with a free_dance segment containing the skater,
    find the SyTw element and return per-judge GOE."""
    results = []
    for event in events:
        fd = event["segments"].get("free_dance")
        if not fd:
            continue
        # Find the skater
        skater_entry = None
        for sk in fd["skaters"]:
            if sk["slug"] == SKATER:
                skater_entry = sk
                break
        if not skater_entry:
            continue
        # Find the twizzle element
        twizzle = None
        for elem in skater_entry.get("elements", []):
            if "SyTw" in elem["name"]:
                twizzle = elem
                break
        if not twizzle:
            continue

        goe_dict = twizzle["goe"]
        panel_avg = sum(goe_dict.values()) / len(goe_dict)

        results.append({
            "event": event["name"],
            "competition": event["competition"],
            "date": event["date"],
            "element": twizzle["name"],
            "base_value": twizzle["base_value"],
            "goe": goe_dict,
            "panel_avg": panel_avg,
            "panel_judges": set(goe_dict.keys()),
        })
    return results


def find_repeat_judges(twizzle_events):
    """Find judges who appeared at 2+ events in the twizzle data."""
    judge_events = defaultdict(list)
    for te in twizzle_events:
        for judge_slug in te["panel_judges"]:
            judge_events[judge_slug].append(te["competition"])
    return {j: comps for j, comps in judge_events.items() if len(comps) >= 2}


def get_judge_info(events):
    """Build a slug -> (name, country) mapping from all free_dance judge panels."""
    info = {}
    for event in events:
        fd = event["segments"].get("free_dance")
        if not fd:
            continue
        for j in fd["judges"]:
            info[j["slug"]] = (j["name"], j["country"])
    return info


def main():
    events = load_data()
    twizzle_events = find_twizzle_goe(events)
    repeat_judges = find_repeat_judges(twizzle_events)
    judge_info = get_judge_info(events)

    # Sort events by date chronologically
    twizzle_events.sort(key=lambda x: datetime.strptime(x["date"], "%b %d, %Y"))

    # Print event summary
    print("=" * 100)
    print("FBG TWIZZLE GOE ACROSS EVENTS")
    print("=" * 100)
    for te in twizzle_events:
        print(f"  {te['date']:>12}  {te['competition']:>6}  {te['element']:<22}  "
              f"base={te['base_value']:.2f}  panel_avg={te['panel_avg']:.2f}")
    print()

    # Build the cross-reference table
    print("=" * 100)
    print("REPEAT JUDGE TWIZZLE GOE CROSS-REFERENCE")
    print("=" * 100)

    # Header
    event_cols = [(te["competition"], te["date"]) for te in twizzle_events]
    header = f"{'Judge':<30} {'Country':>4}"
    for comp, date in event_cols:
        header += f" | {comp:>6} GOE  avg  dev"
    print(header)
    print("-" * len(header))

    # Sort repeat judges by number of events (desc), then name
    sorted_judges = sorted(repeat_judges.keys(),
                           key=lambda j: (-len(repeat_judges[j]), judge_info.get(j, ("", ""))[0]))

    for judge_slug in sorted_judges:
        name, country = judge_info.get(judge_slug, (judge_slug, "???"))
        row = f"{name:<30} {country:>4}"
        for te in twizzle_events:
            if judge_slug in te["goe"]:
                goe = te["goe"][judge_slug]
                avg = te["panel_avg"]
                dev = goe - avg
                row += f" | {te['competition']:>6}  {goe:>+3d}  {avg:>+.1f}  {dev:>+.2f}"
            else:
                row += f" | {te['competition']:>6}   -     -     -  "
        print(row)

    # Olympic-specific analysis
    print()
    print("=" * 100)
    print("OLYMPIC TWIZZLE ANALYSIS — REPEAT JUDGES vs PANEL")
    print("=" * 100)
    oly_event = next((te for te in twizzle_events if te["competition"] == OLYMPICS_COMP), None)
    if not oly_event:
        print("No Olympic free dance data found.")
        return

    print(f"Olympic twizzle: {oly_event['element']}  base={oly_event['base_value']:.2f}  "
          f"panel_avg={oly_event['panel_avg']:.2f}")
    print()

    # For each repeat judge at the Olympics, compare their clean-event avg deviation
    # to their Olympic deviation
    print(f"{'Judge':<30} {'Ctry':>4}  {'Oly GOE':>7}  {'Oly Dev':>7}  "
          f"{'Clean Avg GOE':>13}  {'Clean Avg Dev':>13}  {'Shift':>6}")
    print("-" * 95)

    repeat_at_oly = []
    for judge_slug in sorted_judges:
        if judge_slug not in oly_event["goe"]:
            continue
        name, country = judge_info.get(judge_slug, (judge_slug, "???"))
        oly_goe = oly_event["goe"][judge_slug]
        oly_dev = oly_goe - oly_event["panel_avg"]

        # Get their GOE at non-Olympic events
        clean_goes = []
        clean_devs = []
        for te in twizzle_events:
            if te["competition"] == OLYMPICS_COMP:
                continue
            if judge_slug in te["goe"]:
                g = te["goe"][judge_slug]
                clean_goes.append(g)
                clean_devs.append(g - te["panel_avg"])

        if not clean_goes:
            continue

        clean_avg_goe = sum(clean_goes) / len(clean_goes)
        clean_avg_dev = sum(clean_devs) / len(clean_devs)
        shift = oly_dev - clean_avg_dev

        repeat_at_oly.append({
            "name": name, "country": country,
            "oly_goe": oly_goe, "oly_dev": oly_dev,
            "clean_avg_goe": clean_avg_goe, "clean_avg_dev": clean_avg_dev,
            "shift": shift,
        })

        print(f"{name:<30} {country:>4}  {oly_goe:>+7d}  {oly_dev:>+7.2f}  "
              f"{clean_avg_goe:>+13.2f}  {clean_avg_dev:>+13.2f}  {shift:>+6.2f}")

    if repeat_at_oly:
        print()
        avg_shift = sum(r["shift"] for r in repeat_at_oly) / len(repeat_at_oly)
        avg_oly_dev = sum(r["oly_dev"] for r in repeat_at_oly) / len(repeat_at_oly)
        avg_clean_dev = sum(r["clean_avg_dev"] for r in repeat_at_oly) / len(repeat_at_oly)
        print(f"SUMMARY ({len(repeat_at_oly)} repeat judges at Olympics):")
        print(f"  Avg deviation at clean events:  {avg_clean_dev:>+.2f}")
        print(f"  Avg deviation at Olympics:       {avg_oly_dev:>+.2f}")
        print(f"  Avg shift (Oly - clean):         {avg_shift:>+.2f}")
        if avg_shift < -0.1:
            print("  → Repeat judges scored LOWER relative to panel at Olympics vs their clean-event pattern")
        elif avg_shift > 0.1:
            print("  → Repeat judges scored HIGHER relative to panel at Olympics vs their clean-event pattern")
        else:
            print("  → Repeat judges scored roughly THE SAME relative to panel at Olympics vs clean events")

    # Also show: Olympic team event twizzle if available
    olyt_event = next((te for te in twizzle_events if te["competition"] == "olyt"), None)
    if olyt_event:
        print()
        print(f"Note: Olympic TEAM event twizzle panel_avg was {olyt_event['panel_avg']:.2f} "
              f"(element: {olyt_event['element']})")


if __name__ == "__main__":
    main()
