"""
Analyze Madison Chock / Evan Bates free dance scoring across 3 events:
  gpf (GP Final, Dec 4 2025), olyt (Olympic Team, Feb 6 2026), oly (Olympics Individual, Feb 9 2026)

Outputs element-by-element, PCS, and judge-level comparisons, plus video clip recommendations.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

DATA_PATH = Path("data/2526_detailed_scores.json")
SKATER = "madison_chock_evan_bates"
EVENTS = ["gpf", "olyt", "oly"]
EVENT_LABELS = {
    "gpf": "GP Final (Dec 4)",
    "olyt": "Oly Team (Feb 6)",
    "oly": "Olympics (Feb 9)",
}


def load_data():
    with open(DATA_PATH) as f:
        all_comps = json.load(f)
    comps = {}
    for c in all_comps:
        if c["competition"] in EVENTS:
            comps[c["competition"]] = c
    assert len(comps) == 3, f"Expected 3 events, got {list(comps.keys())}"
    return comps


def get_fd(comp):
    return comp["segments"]["free_dance"]


def get_skater(fd, slug):
    for s in fd["skaters"]:
        if s["slug"] == slug:
            return s
    return None


def fmt(val, width=6):
    if isinstance(val, float):
        return f"{val:>{width}.2f}"
    return f"{str(val):>{width}}"


def main():
    comps = load_data()

    # Extract free dance data for MCE at each event
    fds = {}
    mce = {}
    panels = {}
    for ev in EVENTS:
        fd = get_fd(comps[ev])
        fds[ev] = fd
        panels[ev] = {j["slug"]: j for j in fd["judges"]}
        sk = get_skater(fd, SKATER)
        assert sk is not None, f"MCE not found in {ev}"
        mce[ev] = sk

    # ── PART 1: DATA ─────────────────────────────────────────────

    # 1. Panel composition & overlapping judges
    print("=" * 90)
    print("PART 1 — DATA: Madison Chock / Evan Bates Free Dance, 3-Event Comparison")
    print("=" * 90)

    print("\n1. PANEL COMPOSITION")
    print("-" * 70)

    all_judge_slugs = set()
    for ev in EVENTS:
        slugs = set(panels[ev].keys())
        all_judge_slugs |= slugs
        print(f"\n  {EVENT_LABELS[ev]}:")
        for j in fds[ev]["judges"]:
            print(f"    {j['name']:30s} ({j['country']})")

    # Find repeat judges
    repeat_judges = {}
    for slug in all_judge_slugs:
        present_in = [ev for ev in EVENTS if slug in panels[ev]]
        if len(present_in) >= 2:
            name = None
            for ev in present_in:
                name = panels[ev][slug]["name"]
                break
            repeat_judges[slug] = {
                "name": name,
                "country": panels[present_in[0]][slug]["country"],
                "events": present_in,
            }

    print(f"\n  REPEAT JUDGES ({len(repeat_judges)} judges on 2+ panels):")
    for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
        evs = ", ".join(EVENT_LABELS[e].split("(")[0].strip() for e in info["events"])
        print(f"    {info['name']:30s} ({info['country']}) — {evs}")

    # Judges on ALL 3 panels
    three_event_judges = {s: i for s, i in repeat_judges.items() if len(i["events"]) == 3}
    print(f"\n  Judges on ALL 3 panels ({len(three_event_judges)}):")
    for slug, info in sorted(three_event_judges.items(), key=lambda x: x[1]["name"]):
        print(f"    {info['name']:30s} ({info['country']})")

    # 2. Element-by-element comparison
    print("\n\n2. ELEMENT-BY-ELEMENT COMPARISON")
    print("-" * 90)

    # Collect elements per event
    elems = {ev: mce[ev]["elements"] for ev in EVENTS}

    # Build element name mapping across events
    # Elements are in program order; compare by index and name
    max_elems = max(len(elems[ev]) for ev in EVENTS)

    header = f"  {'#':>2} {'Element':>12}"
    for ev in EVENTS:
        header += f"  {'BV':>5} {'AvgGOE':>6} {'GOE$':>5}"
    print(header)
    print("  " + "-" * (len(header) - 2))

    element_diffs = []  # For video recommendations later

    for i in range(max_elems):
        names = []
        row_data = {}
        for ev in EVENTS:
            if i < len(elems[ev]):
                el = elems[ev][i]
                goe_vals = list(el["goe"].values())
                avg_goe = sum(goe_vals) / len(goe_vals) if goe_vals else 0
                # GOE dollar value: avg_goe * (base_value * 0.1) — approximate
                # Actually, let's compute the actual trimmed mean GOE$ from the protocol
                # For now, avg raw GOE is most useful
                row_data[ev] = {
                    "name": el["name"],
                    "bv": el["base_value"],
                    "avg_goe": avg_goe,
                    "goe_vals": goe_vals,
                    "goe_by_judge": el["goe"],
                }
                names.append(el["name"])
            else:
                row_data[ev] = None
                names.append("-")

        # Display row
        display_name = names[0] if len(set(names)) == 1 else "/".join(set(n for n in names if n != "-"))
        line = f"  {i+1:>2} {display_name:>12}"
        avg_goes = []
        for ev in EVENTS:
            d = row_data[ev]
            if d:
                # Compute GOE in points (approximate: each GOE step = 10% of BV)
                goe_pts = d["avg_goe"] * d["bv"] * 0.1
                line += f"  {d['bv']:>5.2f} {d['avg_goe']:>+6.2f} {goe_pts:>+5.2f}"
                avg_goes.append(d["avg_goe"])
            else:
                line += f"  {'—':>5} {'—':>6} {'—':>5}"
                avg_goes.append(None)
        print(line)

        # Track GOE shifts for video recommendations
        if all(g is not None for g in avg_goes):
            gpf_goe = avg_goes[0]
            olyt_goe = avg_goes[1]
            oly_goe = avg_goes[2]
            element_diffs.append({
                "index": i,
                "name": display_name,
                "gpf_goe": gpf_goe,
                "olyt_goe": olyt_goe,
                "oly_goe": oly_goe,
                "olyt_vs_gpf": olyt_goe - gpf_goe,
                "oly_vs_olyt": oly_goe - olyt_goe,
                "oly_vs_gpf": oly_goe - gpf_goe,
                "bv": row_data["gpf"]["bv"],
                "gpf_data": row_data["gpf"],
                "olyt_data": row_data["olyt"],
                "oly_data": row_data["oly"],
            })

    # Repeat judge GOE detail for each element
    print("\n  REPEAT JUDGE GOE DETAIL (judges on all 3 panels):")
    if not three_event_judges:
        print("    (no judges on all 3 panels)")
    else:
        for i in range(max_elems):
            el_name = elems["gpf"][i]["name"] if i < len(elems["gpf"]) else "?"
            print(f"\n    Element {i+1}: {el_name}")
            header = f"      {'Judge':30s}"
            for ev in EVENTS:
                header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
            print(header)

            for slug, info in sorted(three_event_judges.items(), key=lambda x: x[1]["name"]):
                line = f"      {info['name']:30s}"
                for ev in EVENTS:
                    if i < len(elems[ev]):
                        goe = elems[ev][i]["goe"].get(slug, None)
                        line += f"  {goe:>+10d}" if goe is not None else f"  {'—':>10}"
                    else:
                        line += f"  {'—':>10}"
                print(line)

    # Also show repeat judges who are on 2 panels
    two_event_judges = {s: i for s, i in repeat_judges.items() if len(i["events"]) == 2}
    if two_event_judges:
        print(f"\n  REPEAT JUDGE GOE DETAIL (judges on exactly 2 panels):")
        for i in range(max_elems):
            el_name = elems["gpf"][i]["name"] if i < len(elems["gpf"]) else "?"
            print(f"\n    Element {i+1}: {el_name}")
            header = f"      {'Judge':30s} {'Events':20s}"
            for ev in EVENTS:
                header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
            print(header)

            for slug, info in sorted(two_event_judges.items(), key=lambda x: x[1]["name"]):
                evs_str = "+".join(e for e in info["events"])
                line = f"      {info['name']:30s} {evs_str:20s}"
                for ev in EVENTS:
                    if ev in info["events"] and i < len(elems[ev]):
                        goe = elems[ev][i]["goe"].get(slug, None)
                        line += f"  {goe:>+10d}" if goe is not None else f"  {'—':>10}"
                    else:
                        line += f"  {'—':>10}"
                print(line)

    # 3. PCS comparison
    print("\n\n3. PCS COMPARISON PER COMPONENT")
    print("-" * 70)

    pcs_comps = ["composition", "presentation", "skating_skills"]

    for comp_name in pcs_comps:
        print(f"\n  {comp_name.upper()}:")
        header = f"    {'':30s}"
        for ev in EVENTS:
            header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
        print(header)

        # Panel averages
        avgs = {}
        for ev in EVENTS:
            vals = [mce[ev]["pcs_components"][j][comp_name] for j in mce[ev]["pcs_components"]]
            avgs[ev] = sum(vals) / len(vals)
        line = f"    {'Panel Average':30s}"
        for ev in EVENTS:
            line += f"  {avgs[ev]:>10.2f}"
        print(line)

        # Repeat judges
        for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
            line = f"    {info['name']:30s}"
            for ev in EVENTS:
                if ev in info["events"] and slug in mce[ev]["pcs_components"]:
                    val = mce[ev]["pcs_components"][slug][comp_name]
                    line += f"  {val:>10.2f}"
                else:
                    line += f"  {'—':>10}"
            print(line)

    # PCS totals per judge
    print(f"\n  PCS TOTAL (per judge):")
    header = f"    {'':30s}"
    for ev in EVENTS:
        header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
    print(header)

    pcs_avgs = {}
    for ev in EVENTS:
        vals = [mce[ev]["pcs_tally"][j]["score"] for j in mce[ev]["pcs_tally"]]
        pcs_avgs[ev] = sum(vals) / len(vals)
    line = f"    {'Panel Average':30s}"
    for ev in EVENTS:
        line += f"  {pcs_avgs[ev]:>10.2f}"
    print(line)

    for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:30s}"
        for ev in EVENTS:
            if ev in info["events"] and slug in mce[ev]["pcs_tally"]:
                val = mce[ev]["pcs_tally"][slug]["score"]
                line += f"  {val:>10.2f}"
            else:
                line += f"  {'—':>10}"
        print(line)

    # 4. Total score breakdown
    print("\n\n4. TOTAL SCORE BREAKDOWN")
    print("-" * 70)

    # Compute TES (total element score) = sum of BV + GOE for each element
    # Actually we need the protocol TES. Let's compute from elements.
    # TES = sum(base_value) + sum(trimmed_goe_in_points)
    # PCS = from pcs_tally (trimmed mean * factor)
    # We can approximate or just use total_score - PCS to get TES

    print(f"\n  {'':25s}", end="")
    for ev in EVENTS:
        print(f"  {EVENT_LABELS[ev].split('(')[0].strip():>12}", end="")
    print()

    # Total scores
    print(f"  {'Total Score':25s}", end="")
    for ev in EVENTS:
        print(f"  {mce[ev]['total_score']:>12.2f}", end="")
    print()

    # Compute BV total
    print(f"  {'Base Value Total':25s}", end="")
    bv_totals = {}
    for ev in EVENTS:
        bv = sum(el["base_value"] for el in mce[ev]["elements"])
        bv_totals[ev] = bv
        print(f"  {bv:>12.2f}", end="")
    print()

    # TES approx: We need actual scores. Let's compute from judge_scores and pcs_tally.
    # total_score is the official score. PCS is trimmed mean of pcs_tally scores * factor.
    # For ice dance FD, PCS factor = 1.0 (the pcs_tally already has the factored score)
    # Actually, let's see — pcs_tally scores are per-judge factored scores.
    # The official PCS = trimmed mean of pcs_tally scores.
    # Let's compute trimmed mean (drop highest and lowest from 9 judges, average remaining 7)
    def trimmed_mean(values):
        if len(values) <= 2:
            return sum(values) / len(values)
        s = sorted(values)
        trimmed = s[1:-1]  # drop min and max
        return sum(trimmed) / len(trimmed)

    pcs_official = {}
    for ev in EVENTS:
        vals = [mce[ev]["pcs_tally"][j]["score"] for j in mce[ev]["pcs_tally"]]
        pcs_official[ev] = trimmed_mean(vals)

    print(f"  {'PCS (trimmed mean)':25s}", end="")
    for ev in EVENTS:
        print(f"  {pcs_official[ev]:>12.2f}", end="")
    print()

    tes = {}
    print(f"  {'TES (total - PCS)':25s}", end="")
    for ev in EVENTS:
        tes[ev] = mce[ev]["total_score"] - pcs_official[ev]
        print(f"  {tes[ev]:>12.2f}", end="")
    print()

    goe_total = {}
    print(f"  {'GOE Total (TES - BV)':25s}", end="")
    for ev in EVENTS:
        goe_total[ev] = tes[ev] - bv_totals[ev]
        print(f"  {goe_total[ev]:>12.2f}", end="")
    print()

    # Deltas
    print(f"\n  DELTAS (vs GP Final):")
    print(f"  {'':25s}  {'':>12}  {'olyt-gpf':>12}  {'oly-gpf':>12}")
    print(f"  {'Total Score':25s}  {'':>12}  {mce['olyt']['total_score']-mce['gpf']['total_score']:>+12.2f}  {mce['oly']['total_score']-mce['gpf']['total_score']:>+12.2f}")
    print(f"  {'TES':25s}  {'':>12}  {tes['olyt']-tes['gpf']:>+12.2f}  {tes['oly']-tes['gpf']:>+12.2f}")
    print(f"  {'PCS':25s}  {'':>12}  {pcs_official['olyt']-pcs_official['gpf']:>+12.2f}  {pcs_official['oly']-pcs_official['gpf']:>+12.2f}")
    print(f"  {'GOE Total':25s}  {'':>12}  {goe_total['olyt']-goe_total['gpf']:>+12.2f}  {goe_total['oly']-goe_total['gpf']:>+12.2f}")
    print(f"  {'Base Value':25s}  {'':>12}  {bv_totals['olyt']-bv_totals['gpf']:>+12.2f}  {bv_totals['oly']-bv_totals['gpf']:>+12.2f}")

    print(f"\n  DELTAS (oly vs olyt — same 3-day window):")
    print(f"  {'Total Score':25s}  {mce['oly']['total_score']-mce['olyt']['total_score']:>+12.2f}")
    print(f"  {'TES':25s}  {tes['oly']-tes['olyt']:>+12.2f}")
    print(f"  {'PCS':25s}  {pcs_official['oly']-pcs_official['olyt']:>+12.2f}")
    print(f"  {'GOE Total':25s}  {goe_total['oly']-goe_total['olyt']:>+12.2f}")
    print(f"  {'Base Value':25s}  {bv_totals['oly']-bv_totals['olyt']:>+12.2f}")

    # 5. Judge-by-judge shift analysis for repeat judges
    print("\n\n5. JUDGE-BY-JUDGE SHIFT ANALYSIS (repeat judges)")
    print("-" * 70)

    print(f"\n  TOTAL JUDGE SCORE (technical + PCS combined):")
    header = f"    {'Judge':30s} {'Country':>7}"
    for ev in EVENTS:
        header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
    header += "  olyt-gpf   oly-gpf  oly-olyt"
    print(header)

    for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:30s} {info['country']:>7}"
        scores = {}
        for ev in EVENTS:
            if ev in info["events"] and slug in mce[ev]["judge_scores"]:
                s = mce[ev]["judge_scores"][slug]["score"]
                scores[ev] = s
                line += f"  {s:>10.2f}"
            else:
                scores[ev] = None
                line += f"  {'—':>10}"

        # Deltas
        if scores.get("olyt") is not None and scores.get("gpf") is not None:
            line += f"  {scores['olyt']-scores['gpf']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        if scores.get("oly") is not None and scores.get("gpf") is not None:
            line += f"  {scores['oly']-scores['gpf']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        if scores.get("oly") is not None and scores.get("olyt") is not None:
            line += f"  {scores['oly']-scores['olyt']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        print(line)

    # GOE sum per repeat judge
    print(f"\n  TOTAL GOE SUM (all elements, raw GOE):")
    header = f"    {'Judge':30s}"
    for ev in EVENTS:
        header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
    header += "  olyt-gpf   oly-gpf  oly-olyt"
    print(header)

    for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:30s}"
        goe_sums = {}
        for ev in EVENTS:
            if ev in info["events"]:
                total_goe = 0
                for el in mce[ev]["elements"]:
                    if slug in el["goe"]:
                        total_goe += el["goe"][slug]
                goe_sums[ev] = total_goe
                line += f"  {total_goe:>+10d}"
            else:
                goe_sums[ev] = None
                line += f"  {'—':>10}"

        if goe_sums.get("olyt") is not None and goe_sums.get("gpf") is not None:
            line += f"  {goe_sums['olyt']-goe_sums['gpf']:>+8d}"
        else:
            line += f"  {'—':>8}"
        if goe_sums.get("oly") is not None and goe_sums.get("gpf") is not None:
            line += f"  {goe_sums['oly']-goe_sums['gpf']:>+8d}"
        else:
            line += f"  {'—':>8}"
        if goe_sums.get("oly") is not None and goe_sums.get("olyt") is not None:
            line += f"  {goe_sums['oly']-goe_sums['olyt']:>+8d}"
        else:
            line += f"  {'—':>8}"
        print(line)

    # PCS shift for repeat judges
    print(f"\n  PCS SHIFT (per judge total):")
    header = f"    {'Judge':30s}"
    for ev in EVENTS:
        header += f"  {EVENT_LABELS[ev].split('(')[0].strip():>10}"
    header += "  olyt-gpf   oly-gpf  oly-olyt"
    print(header)

    for slug, info in sorted(repeat_judges.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:30s}"
        pcs_scores = {}
        for ev in EVENTS:
            if ev in info["events"] and slug in mce[ev]["pcs_tally"]:
                s = mce[ev]["pcs_tally"][slug]["score"]
                pcs_scores[ev] = s
                line += f"  {s:>10.2f}"
            else:
                pcs_scores[ev] = None
                line += f"  {'—':>10}"

        if pcs_scores.get("olyt") is not None and pcs_scores.get("gpf") is not None:
            line += f"  {pcs_scores['olyt']-pcs_scores['gpf']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        if pcs_scores.get("oly") is not None and pcs_scores.get("gpf") is not None:
            line += f"  {pcs_scores['oly']-pcs_scores['gpf']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        if pcs_scores.get("oly") is not None and pcs_scores.get("olyt") is not None:
            line += f"  {pcs_scores['oly']-pcs_scores['olyt']:>+8.2f}"
        else:
            line += f"  {'—':>8}"
        print(line)

    # ── PART 2: VIDEO RECOMMENDATIONS ────────────────────────────

    print("\n\n" + "=" * 90)
    print("PART 2 — VIDEO RECOMMENDATIONS: Best Clips for Side-by-Side Comparison")
    print("=" * 90)

    # Sort elements by most interesting scoring changes
    # Key metric: oly vs olyt GOE shift (same 3-day window, most comparable)
    # Secondary: oly vs gpf shift

    # Also factor in: same element name across events, and BV (higher BV = more visual impact)
    scored_recs = []
    for diff in element_diffs:
        # "Interest score" = magnitude of scoring change weighted by visibility
        # The olyt→oly drop is most interesting (3-day window, same venue)
        interest = abs(diff["oly_vs_olyt"]) * 2 + abs(diff["oly_vs_gpf"])

        # Bonus for elements with same name across all events (direct comparison)
        names = [
            diff["gpf_data"]["name"],
            diff["olyt_data"]["name"],
            diff["oly_data"]["name"],
        ]
        same_element = len(set(names)) == 1
        if same_element:
            interest *= 1.5

        # Bonus for higher BV (more prominent elements)
        interest *= (1 + diff["bv"] / 10)

        diff["interest"] = interest
        diff["same_element"] = same_element
        diff["names"] = names
        scored_recs.append(diff)

    scored_recs.sort(key=lambda x: x["interest"], reverse=True)

    # Also find the most controversial elements: where repeat judges shifted the most
    print("\n  ELEMENT RANKING BY SCORING VOLATILITY (most changed → least changed):")
    print(f"  {'#':>2} {'Element':>12} {'Same?':>5} {'GPF GOE':>8} {'OlyT GOE':>9} {'Oly GOE':>8} {'OlyT-GPF':>9} {'Oly-OlyT':>9} {'Oly-GPF':>8}")
    for diff in scored_recs:
        same_str = "YES" if diff["same_element"] else "no"
        print(f"  {diff['index']+1:>2} {diff['name']:>12} {same_str:>5} "
              f"{diff['gpf_goe']:>+8.2f} {diff['olyt_goe']:>+9.2f} {diff['oly_goe']:>+8.2f} "
              f"{diff['olyt_vs_gpf']:>+9.2f} {diff['oly_vs_olyt']:>+9.2f} {diff['oly_vs_gpf']:>+8.2f}")

    # Top recommendations
    top_n = 5
    print(f"\n\n  TOP {top_n} RECOMMENDED CLIPS FOR VIRAL VIDEO:")
    print("=" * 90)

    for rank, diff in enumerate(scored_recs[:top_n], 1):
        print(f"\n  CLIP {rank}: Element {diff['index']+1} — {diff['name']}")
        print(f"  " + "-" * 60)

        for ev in EVENTS:
            data = diff[f"{ev}_data"]
            print(f"    {EVENT_LABELS[ev]:20s}: BV={data['bv']:.2f}, Avg GOE={data['avg_goe']:+.2f}, "
                  f"Name={data['name']}")

        print(f"    Shifts: OlyTeam vs GPF: {diff['olyt_vs_gpf']:+.2f} GOE | "
              f"Olympics vs OlyTeam: {diff['oly_vs_olyt']:+.2f} GOE | "
              f"Olympics vs GPF: {diff['oly_vs_gpf']:+.2f} GOE")

        # Show repeat judge detail for this element
        if three_event_judges:
            print(f"    Repeat judges (all 3 events):")
            for slug, info in sorted(three_event_judges.items(), key=lambda x: x[1]["name"]):
                goe_at = {}
                for ev in EVENTS:
                    idx = diff["index"]
                    if idx < len(elems[ev]) and slug in elems[ev][idx]["goe"]:
                        goe_at[ev] = elems[ev][idx]["goe"][slug]
                    else:
                        goe_at[ev] = None
                vals = ", ".join(
                    f"{EVENT_LABELS[ev].split('(')[0].strip()}={goe_at[ev]:+d}" if goe_at[ev] is not None else f"{EVENT_LABELS[ev].split('(')[0].strip()}=—"
                    for ev in EVENTS
                )
                shift_str = ""
                if goe_at.get("olyt") is not None and goe_at.get("oly") is not None:
                    s = goe_at["oly"] - goe_at["olyt"]
                    if s != 0:
                        shift_str = f" (oly-olyt: {s:+d})"
                print(f"      {info['name']:28s}: {vals}{shift_str}")

        # Editorial commentary
        print(f"\n    WHY THIS IS INTERESTING:")
        if diff["oly_vs_olyt"] < -0.3:
            print(f"      → Olympics individual scored LOWER than team event by {abs(diff['oly_vs_olyt']):.2f} avg GOE")
            print(f"        despite being 3 days apart at the same venue. Viewers can judge if")
            print(f"        the quality difference justifies a {abs(diff['oly_vs_olyt']):.2f}-point GOE swing.")
        elif diff["olyt_vs_gpf"] > 0.3:
            print(f"      → Team event scored HIGHER than GP Final by {diff['olyt_vs_gpf']:.2f} avg GOE,")
            print(f"        then dropped at individual event. Suspicious pattern?")
        elif diff["oly_vs_gpf"] < -0.3:
            print(f"      → Olympics scored LOWER than GP Final by {abs(diff['oly_vs_gpf']):.2f} avg GOE.")
            print(f"        Did the performance actually get worse over the season?")
        else:
            print(f"      → Notable scoring volatility across events for the same element.")
        if diff["same_element"]:
            print(f"      → SAME element name at all 3 events — perfect for direct visual comparison.")

    # Summary narrative
    print("\n\n  SUMMARY NARRATIVE FOR VIDEO:")
    print("  " + "-" * 60)

    total_gpf = mce["gpf"]["total_score"]
    total_olyt = mce["olyt"]["total_score"]
    total_oly = mce["oly"]["total_score"]
    print(f"  MCE Free Dance scores: GPF={total_gpf:.2f}, OlyTeam={total_olyt:.2f}, Olympics={total_oly:.2f}")
    print(f"  OlyTeam vs GPF: {total_olyt-total_gpf:+.2f} | Olympics vs OlyTeam: {total_oly-total_olyt:+.2f}")
    print(f"  TES shift (olyt→oly): {tes['oly']-tes['olyt']:+.2f} | PCS shift: {pcs_official['oly']-pcs_official['olyt']:+.2f}")

    # Which component of the score drove the olyt→oly difference?
    tes_pct = abs(tes['oly']-tes['olyt']) / (abs(tes['oly']-tes['olyt']) + abs(pcs_official['oly']-pcs_official['olyt']) + 0.001) * 100
    pcs_pct = 100 - tes_pct
    print(f"  The olyt→oly drop is {tes_pct:.0f}% TES / {pcs_pct:.0f}% PCS")


if __name__ == "__main__":
    main()
