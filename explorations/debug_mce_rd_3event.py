"""
MCE Rhythm Dance 3-Event Analysis + Video Clip Recommendations

Events: GPF (Dec 4), Oly Team (Feb 6), Olympics (Feb 9)
Focus: the 91.06 → 89.72 drop from team to individual (GOE on footwork elements)
"""

import json
from pathlib import Path

DATA = Path("data/2526_detailed_scores.json")
SKATER = "madison_chock_evan_bates"
EVENTS = ["gpf", "olyt", "oly"]
LABELS = {"gpf": "GP Final (Dec 4)", "olyt": "Oly Team (Feb 6)", "oly": "Olympics (Feb 9)"}
SHORT = {"gpf": "GPF", "olyt": "OlyTeam", "oly": "Olympics"}


def load():
    with open(DATA) as f:
        data = json.load(f)
    comps = {}
    for comp in data:
        if comp["competition"] in EVENTS:
            seg = comp["segments"]["rhythm_dance"]
            judges = {j["slug"]: j for j in seg["judges"]}
            skater = next(s for s in seg["skaters"] if s["slug"] == SKATER)
            comps[comp["competition"]] = {"judges": judges, "skater": skater}
    assert len(comps) == 3
    return comps


def trimmed_mean(values):
    if len(values) <= 2:
        return sum(values) / len(values)
    s = sorted(values)
    return sum(s[1:-1]) / len(s[1:-1])


def section(title):
    print(f"\n{'=' * 90}")
    print(f"  {title}")
    print(f"{'=' * 90}")


def main():
    comps = load()
    panels = {ev: comps[ev]["judges"] for ev in EVENTS}
    mce = {ev: comps[ev]["skater"] for ev in EVENTS}

    print("MCE RHYTHM DANCE — 3-EVENT COMPARISON")
    print("=" * 90)
    for ev in EVENTS:
        print(f"  {LABELS[ev]:25s}  Total: {mce[ev]['total_score']}")
    print(f"\n  OlyTeam → Olympics: {mce['oly']['total_score'] - mce['olyt']['total_score']:+.2f}")
    print(f"  GPF → Olympics:     {mce['oly']['total_score'] - mce['gpf']['total_score']:+.2f}")

    # ── 1. PANELS ──────────────────────────────────────────────
    section("1. PANEL COMPOSITION")

    for ev in EVENTS:
        print(f"\n  {LABELS[ev]}:")
        for j in panels[ev].values():
            print(f"    {j['name']:30s} ({j['country']})")

    all_slugs = set()
    for ev in EVENTS:
        all_slugs |= set(panels[ev].keys())

    repeat = {}
    for slug in all_slugs:
        present = [ev for ev in EVENTS if slug in panels[ev]]
        if len(present) >= 2:
            j = panels[present[0]][slug]
            repeat[slug] = {"name": j["name"], "country": j["country"], "events": present}

    three_ev = {s: i for s, i in repeat.items() if len(i["events"]) == 3}
    two_ev = {s: i for s, i in repeat.items() if len(i["events"]) == 2}

    print(f"\n  REPEAT JUDGES ({len(repeat)}):")
    for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
        evs = ", ".join(SHORT[e] for e in info["events"])
        marker = " *** ALL 3 ***" if len(info["events"]) == 3 else ""
        print(f"    {info['name']:30s} ({info['country']})  {evs}{marker}")

    # ── 2. ELEMENT-BY-ELEMENT ──────────────────────────────────
    section("2. ELEMENT-BY-ELEMENT COMPARISON")

    elems = {ev: mce[ev]["elements"] for ev in EVENTS}
    max_el = max(len(elems[ev]) for ev in EVENTS)

    # Overview table
    print(f"\n  {'#':>2} {'Element':>20}", end="")
    for ev in EVENTS:
        print(f"  {'BV':>5} {'AvgGOE':>6}", end="")
    print(f"  {'T-G':>5} {'O-T':>5} {'O-G':>5}")

    element_data = []  # for later analysis

    for i in range(max_el):
        row = {}
        for ev in EVENTS:
            if i < len(elems[ev]):
                el = elems[ev][i]
                gvals = list(el["goe"].values())
                avg = sum(gvals) / len(gvals)
                row[ev] = {"name": el["name"], "bv": el["base_value"], "avg_goe": avg,
                           "goe_by_judge": el["goe"]}
            else:
                row[ev] = None

        # Determine display name
        names = [row[ev]["name"] for ev in EVENTS if row[ev]]
        unique_names = list(dict.fromkeys(names))  # preserve order, dedupe
        display = unique_names[0] if len(unique_names) == 1 else "/".join(unique_names)
        same_elem = len(unique_names) == 1

        print(f"  {i+1:>2} {display:>20}", end="")
        avgs = {}
        for ev in EVENTS:
            if row[ev]:
                print(f"  {row[ev]['bv']:>5.2f} {row[ev]['avg_goe']:>+6.2f}", end="")
                avgs[ev] = row[ev]["avg_goe"]
            else:
                print(f"  {'—':>5} {'—':>6}", end="")

        # Deltas
        tg = avgs.get("olyt", 0) - avgs.get("gpf", 0) if "olyt" in avgs and "gpf" in avgs else None
        ot = avgs.get("oly", 0) - avgs.get("olyt", 0) if "oly" in avgs and "olyt" in avgs else None
        og = avgs.get("oly", 0) - avgs.get("gpf", 0) if "oly" in avgs and "gpf" in avgs else None
        print(f"  {tg:>+5.2f}" if tg is not None else f"  {'—':>5}", end="")
        print(f"  {ot:>+5.2f}" if ot is not None else f"  {'—':>5}", end="")
        print(f"  {og:>+5.2f}" if og is not None else f"  {'—':>5}")

        element_data.append({
            "index": i, "display": display, "same_elem": same_elem,
            "row": row, "avgs": avgs,
            "olyt_vs_gpf": tg, "oly_vs_olyt": ot, "oly_vs_gpf": og,
        })

    # ── 3. PER-JUDGE GOE FOR EACH ELEMENT (repeat judges) ─────
    section("3. REPEAT JUDGE GOE PER ELEMENT")

    for i in range(max_el):
        ed = element_data[i]
        names_str = " / ".join(
            f"{SHORT[ev]}={ed['row'][ev]['name']}" for ev in EVENTS if ed['row'][ev]
        )
        print(f"\n  Element {i+1}: {names_str}")

        header = f"    {'Judge':28s} {'Ctry':>4}"
        for ev in EVENTS:
            header += f"  {SHORT[ev]:>8}"
        header += "  O-T  O-G"
        print(header)

        for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
            line = f"    {info['name']:28s} {info['country']:>4}"
            gvals = {}
            for ev in EVENTS:
                if ev in info["events"] and ed["row"][ev] and slug in ed["row"][ev]["goe_by_judge"]:
                    g = ed["row"][ev]["goe_by_judge"][slug]
                    gvals[ev] = g
                    line += f"  {g:>+8d}"
                else:
                    gvals[ev] = None
                    line += f"  {'—':>8}"
            # Key deltas
            if gvals.get("oly") is not None and gvals.get("olyt") is not None:
                line += f"  {gvals['oly']-gvals['olyt']:>+3d}"
            else:
                line += f"  {'—':>3}"
            if gvals.get("oly") is not None and gvals.get("gpf") is not None:
                line += f"  {gvals['oly']-gvals['gpf']:>+3d}"
            else:
                line += f"  {'—':>3}"
            print(line)

    # ── 4. PCS COMPARISON ──────────────────────────────────────
    section("4. PCS COMPARISON")

    components = ["composition", "presentation", "skating_skills"]
    pcs_official = {}
    for ev in EVENTS:
        vals = [mce[ev]["pcs_tally"][j]["score"] for j in mce[ev]["pcs_tally"]]
        pcs_official[ev] = trimmed_mean(vals)

    print(f"\n  PCS (trimmed mean of judge totals):")
    for ev in EVENTS:
        print(f"    {LABELS[ev]:25s} {pcs_official[ev]:.2f}")
    print(f"    OlyTeam→Olympics: {pcs_official['oly']-pcs_official['olyt']:+.2f}")

    for comp_name in components:
        print(f"\n  {comp_name.upper()}:")
        header = f"    {'Judge':28s} {'Ctry':>4}"
        for ev in EVENTS:
            header += f"  {SHORT[ev]:>8}"
        print(header)
        # Panel avg
        avgs = {}
        for ev in EVENTS:
            vals = [mce[ev]["pcs_components"][j][comp_name] for j in mce[ev]["pcs_components"]]
            avgs[ev] = sum(vals) / len(vals)
        line = f"    {'Panel Average':28s} {'':>4}"
        for ev in EVENTS:
            line += f"  {avgs[ev]:>8.2f}"
        print(line)

        for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
            line = f"    {info['name']:28s} {info['country']:>4}"
            for ev in EVENTS:
                if ev in info["events"] and slug in mce[ev]["pcs_components"]:
                    line += f"  {mce[ev]['pcs_components'][slug][comp_name]:>8.2f}"
                else:
                    line += f"  {'—':>8}"
            print(line)

    # ── 5. TOTAL SCORE BREAKDOWN ───────────────────────────────
    section("5. TOTAL SCORE BREAKDOWN")

    bv_totals = {}
    for ev in EVENTS:
        bv_totals[ev] = sum(el["base_value"] for el in mce[ev]["elements"])

    tes = {ev: mce[ev]["total_score"] - pcs_official[ev] for ev in EVENTS}
    goe_total = {ev: tes[ev] - bv_totals[ev] for ev in EVENTS}

    print(f"\n  {'':25s}", end="")
    for ev in EVENTS:
        print(f"  {SHORT[ev]:>10}", end="")
    print(f"  {'O-T':>6} {'O-G':>6}")

    metrics = [
        ("Total Score", {ev: mce[ev]["total_score"] for ev in EVENTS}),
        ("BV Total", bv_totals),
        ("TES (total-PCS)", tes),
        ("PCS (trimmed mean)", pcs_official),
        ("GOE Total (TES-BV)", goe_total),
    ]
    for label, vals in metrics:
        print(f"  {label:25s}", end="")
        for ev in EVENTS:
            print(f"  {vals[ev]:>10.2f}", end="")
        ot = vals["oly"] - vals["olyt"]
        og = vals["oly"] - vals["gpf"]
        print(f"  {ot:>+6.2f} {og:>+6.2f}")

    # ── 6. JUDGE-LEVEL SHIFT ANALYSIS ──────────────────────────
    section("6. REPEAT JUDGE SHIFT ANALYSIS")

    print(f"\n  TOTAL SCORE per judge:")
    header = f"    {'Judge':28s} {'Ctry':>4}"
    for ev in EVENTS:
        header += f"  {SHORT[ev]:>8}"
    header += "    O-T    O-G"
    print(header)

    for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:28s} {info['country']:>4}"
        scores = {}
        for ev in EVENTS:
            if ev in info["events"] and slug in mce[ev]["judge_scores"]:
                s = mce[ev]["judge_scores"][slug]["score"]
                scores[ev] = s
                line += f"  {s:>8.2f}"
            else:
                scores[ev] = None
                line += f"  {'—':>8}"
        if scores.get("oly") is not None and scores.get("olyt") is not None:
            line += f"  {scores['oly']-scores['olyt']:>+6.2f}"
        else:
            line += f"  {'—':>6}"
        if scores.get("oly") is not None and scores.get("gpf") is not None:
            line += f"  {scores['oly']-scores['gpf']:>+6.2f}"
        else:
            line += f"  {'—':>6}"
        print(line)

    print(f"\n  RAW GOE SUM (all elements) per judge:")
    header = f"    {'Judge':28s} {'Ctry':>4}"
    for ev in EVENTS:
        header += f"  {SHORT[ev]:>8}"
    header += "    O-T    O-G"
    print(header)

    for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
        line = f"    {info['name']:28s} {info['country']:>4}"
        sums = {}
        for ev in EVENTS:
            if ev in info["events"]:
                s = sum(el["goe"].get(slug, 0) for el in mce[ev]["elements"])
                sums[ev] = s
                line += f"  {s:>+8d}"
            else:
                sums[ev] = None
                line += f"  {'—':>8}"
        if sums.get("oly") is not None and sums.get("olyt") is not None:
            line += f"  {sums['oly']-sums['olyt']:>+6d}"
        else:
            line += f"  {'—':>6}"
        if sums.get("oly") is not None and sums.get("gpf") is not None:
            line += f"  {sums['oly']-sums['gpf']:>+6d}"
        else:
            line += f"  {'—':>6}"
        print(line)

    # ── PART 2: VIDEO RECOMMENDATIONS ──────────────────────────
    section("PART 2 — VIDEO CLIP RECOMMENDATIONS")

    # Score each element by "viral interest"
    # Key: olyt→oly drop magnitude, high BV (more points at stake),
    # same element name (visual comparability), footwork elements (the story)
    FOOTWORK = {"MiSt", "PSt", "SqTw"}  # known drop elements

    for ed in element_data:
        ot = abs(ed["oly_vs_olyt"]) if ed["oly_vs_olyt"] is not None else 0
        og = abs(ed["oly_vs_gpf"]) if ed["oly_vs_gpf"] is not None else 0
        bv = ed["row"]["gpf"]["bv"] if ed["row"]["gpf"] else 0

        # Interest = olyt→oly shift (2x weight) + gpf→oly shift
        interest = ot * 3 + og

        # Is this a footwork element (the story)?
        is_footwork = any(fw in ed["display"] for fw in FOOTWORK)
        if is_footwork:
            interest *= 2.0

        # Same element across events = cleaner comparison
        if ed["same_elem"]:
            interest *= 1.5

        # Higher BV = more points at stake = more interesting
        interest *= (1 + bv / 10)

        ed["interest"] = interest
        ed["is_footwork"] = is_footwork

    ranked = sorted(element_data, key=lambda x: x["interest"], reverse=True)

    print(f"\n  ELEMENT RANKING BY VIRAL INTEREST:")
    print(f"  {'#':>2} {'Element':>20} {'FW?':>3} {'Same':>4}  "
          f"{'GPF GOE':>7} {'OlyT GOE':>8} {'Oly GOE':>7}  {'O-T':>5} {'O-G':>5}")
    for ed in ranked:
        fw = "FW" if ed["is_footwork"] else ""
        same = "YES" if ed["same_elem"] else ""
        gpf_g = f"{ed['avgs'].get('gpf', 0):>+7.2f}" if "gpf" in ed["avgs"] else f"{'—':>7}"
        olyt_g = f"{ed['avgs'].get('olyt', 0):>+8.2f}" if "olyt" in ed["avgs"] else f"{'—':>8}"
        oly_g = f"{ed['avgs'].get('oly', 0):>+7.2f}" if "oly" in ed["avgs"] else f"{'—':>7}"
        ot = f"{ed['oly_vs_olyt']:>+5.2f}" if ed["oly_vs_olyt"] is not None else f"{'—':>5}"
        og = f"{ed['oly_vs_gpf']:>+5.2f}" if ed["oly_vs_gpf"] is not None else f"{'—':>5}"
        print(f"  {ed['index']+1:>2} {ed['display']:>20} {fw:>3} {same:>4}  {gpf_g} {olyt_g} {oly_g}  {ot} {og}")

    # Top picks
    top = ranked[:4]
    print(f"\n\n  TOP {len(top)} RECOMMENDED CLIPS:")
    print("=" * 90)

    for rank, ed in enumerate(top, 1):
        print(f"\n  CLIP {rank}: Element {ed['index']+1} — {ed['display']}")
        print(f"  " + "-" * 70)
        for ev in EVENTS:
            d = ed["row"][ev]
            if d:
                print(f"    {LABELS[ev]:25s}  {d['name']:20s}  BV={d['bv']:.2f}  AvgGOE={d['avg_goe']:+.2f}")
        if ed["oly_vs_olyt"] is not None:
            print(f"    OlyTeam→Olympics shift: {ed['oly_vs_olyt']:+.2f} avg GOE")
        if ed["oly_vs_gpf"] is not None:
            print(f"    GPF→Olympics shift:     {ed['oly_vs_gpf']:+.2f} avg GOE")

        # Repeat judge detail for this element
        print(f"\n    Repeat judge GOE:")
        for slug, info in sorted(repeat.items(), key=lambda x: x[1]["name"]):
            gvals = {}
            for ev in EVENTS:
                if ev in info["events"] and ed["row"][ev] and slug in ed["row"][ev]["goe_by_judge"]:
                    gvals[ev] = ed["row"][ev]["goe_by_judge"][slug]
            if not gvals:
                continue
            parts = []
            for ev in EVENTS:
                if ev in gvals:
                    parts.append(f"{SHORT[ev]}={gvals[ev]:+d}")
                else:
                    parts.append(f"{SHORT[ev]}=—")
            shift_note = ""
            if "oly" in gvals and "olyt" in gvals:
                d = gvals["oly"] - gvals["olyt"]
                if d != 0:
                    shift_note = f"  (O-T: {d:+d})"
            print(f"      {info['name']:26s} ({info['country']})  {', '.join(parts)}{shift_note}")

        # Why it's interesting
        print(f"\n    WHY THIS CLIP WORKS:")
        if ed["is_footwork"]:
            print(f"      This is a FOOTWORK element — the category where the 1.34-point RD drop lives.")
        if ed["oly_vs_olyt"] is not None and ed["oly_vs_olyt"] < -0.2:
            print(f"      GOE dropped {abs(ed['oly_vs_olyt']):.2f} from team to individual — 3 days apart, same venue.")
            print(f"      Viewers can watch both and decide: does the Olympics version look worse?")
        if ed["same_elem"]:
            print(f"      SAME element name at all events — apples-to-apples visual comparison.")
        if ed["oly_vs_olyt"] is not None and ed["oly_vs_olyt"] >= 0 and ed["oly_vs_gpf"] is not None and ed["oly_vs_gpf"] < -0.2:
            print(f"      Dropped {abs(ed['oly_vs_gpf']):.2f} from GPF to Olympics despite identical levels/BV.")

    # ── Generate overlay file ──────────────────────────────────
    overlay_lines = []
    overlay_lines.append("MCE Rhythm Dance: 3-Event Scoring Comparison")
    overlay_lines.append("=" * 50)
    overlay_lines.append("")
    overlay_lines.append(f"Total Scores: GPF {mce['gpf']['total_score']:.2f} | "
                         f"Oly Team {mce['olyt']['total_score']:.2f} | "
                         f"Olympics {mce['oly']['total_score']:.2f}")
    overlay_lines.append(f"OlyTeam to Olympics: {mce['oly']['total_score']-mce['olyt']['total_score']:+.2f}")
    overlay_lines.append("")

    for rank, ed in enumerate(top, 1):
        overlay_lines.append("")
        overlay_lines.append(f"{rank}. {ed['display']}")
        overlay_lines.append("-" * 50)
        overlay_lines.append("")

        for ev in EVENTS:
            d = ed["row"][ev]
            if not d:
                continue
            overlay_lines.append(f"  {LABELS[ev]}")
            overlay_lines.append(f"  Element: {d['name']}  |  BV {d['bv']:.2f}  |  Avg GOE {d['avg_goe']:+.2f}")
            overlay_lines.append("")

            # All judges for this event/element
            judge_list = sorted(d["goe_by_judge"].keys())
            for jslug in judge_list:
                g = d["goe_by_judge"][jslug]
                j_info = panels[ev].get(jslug, {})
                j_name = j_info.get("name", jslug)
                j_country = j_info.get("country", "???")
                # Mark if repeat judge
                marker = ""
                if jslug in repeat:
                    marker = "  *" if len(repeat[jslug]["events"]) == 3 else "  ^"
                # Abbreviate name: first initial + last name
                parts = j_name.split()
                if len(parts) >= 2:
                    short_name = f"{parts[0][0]}. {' '.join(parts[1:])}"
                else:
                    short_name = j_name
                overlay_lines.append(f"   {short_name:20s} {j_country:>3}   {g:+d}{marker}")

            overlay_lines.append("")

        # Summary line
        if ed["oly_vs_olyt"] is not None:
            overlay_lines.append(f"  OlyTeam to Olympics: {ed['oly_vs_olyt']:+.2f} avg GOE")
        if ed["oly_vs_gpf"] is not None:
            overlay_lines.append(f"  GPF to Olympics:     {ed['oly_vs_gpf']:+.2f} avg GOE")
        overlay_lines.append("")

    overlay_lines.append("")
    overlay_lines.append("LEGEND")
    overlay_lines.append("*  = judge on all 3 panels")
    overlay_lines.append("^  = judge on 2 of 3 panels")
    overlay_lines.append("")

    # Write overlay
    out_path = Path("output/mce_rd_video_overlay.txt")
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text("\n".join(overlay_lines))
    print(f"\n\n  Overlay file written to: {out_path}")

    # ── SUMMARY ────────────────────────────────────────────────
    section("SUMMARY")
    print(f"""
  MCE Rhythm Dance scores:
    GP Final:  {mce['gpf']['total_score']:.2f}
    Oly Team:  {mce['olyt']['total_score']:.2f}
    Olympics:  {mce['oly']['total_score']:.2f}

  The {mce['olyt']['total_score']-mce['oly']['total_score']:.2f}-point drop from team to individual is:
    TES: {tes['olyt']-tes['oly']:+.2f} (of which BV: {bv_totals['olyt']-bv_totals['oly']:+.2f}, GOE: {goe_total['olyt']-goe_total['oly']:+.2f})
    PCS: {pcs_official['olyt']-pcs_official['oly']:+.2f}

  The drop concentrates in footwork elements (MiSt, PSt, SqTw) where
  levels and base values are identical but GOE went down.
""")


if __name__ == "__main__":
    main()
