"""Compare free dance scoring for top 3 ice dance teams across 2025-26 season."""

import json
from collections import defaultdict
from statistics import mean

DATA_FILE = "data/2526_detailed_scores.json"

TARGETS = {
    "laurence_fournier_beaudry_guillaume_cizeron": "FBG/Cizeron (FRA)",
    "madison_chock_evan_bates": "Chock/Bates (USA)",
    "piper_gilles_paul_poirier": "Gilles/Poirier (CAN)",
}
SHORT = {
    "laurence_fournier_beaudry_guillaume_cizeron": "FBG/Ciz",
    "madison_chock_evan_bates": "Chk/Bat",
    "piper_gilles_paul_poirier": "Gil/Poi",
}

# GOE value table: GOE grade -> fraction of base value
GOE_FACTOR = {-5: -0.50, -4: -0.40, -3: -0.30, -2: -0.20, -1: -0.10,
               0: 0.00, 1: 0.10, 2: 0.20, 3: 0.30, 4: 0.40, 5: 0.50}


def trimmed_mean_goe(goe_dict):
    """Compute trimmed mean of GOE grades (drop highest and lowest)."""
    vals = sorted(goe_dict.values())
    if len(vals) >= 3:
        vals = vals[1:-1]  # drop min and max
    return mean(vals)


def goe_value(base_value, avg_goe_grade):
    """Approximate GOE value from base value and average GOE grade."""
    # Linear interpolation: each GOE grade = 10% of BV
    return base_value * avg_goe_grade * 0.10


def load_data():
    with open(DATA_FILE) as f:
        return json.load(f)


def find_skater(fd_skaters, slug):
    for sk in fd_skaters:
        if sk["slug"] == slug:
            return sk
    return None


def section(title):
    bar = "=" * 80
    print(f"\n{bar}")
    print(f"  {title}")
    print(bar)


def subsection(title):
    print(f"\n--- {title} ---")


def main():
    data = load_data()

    # Collect all FD appearances for target skaters
    all_events = []
    for comp in data:
        if "free_dance" not in comp.get("segments", {}):
            continue
        fd = comp["segments"]["free_dance"]
        present = {}
        for slug in TARGETS:
            sk = find_skater(fd["skaters"], slug)
            if sk:
                present[slug] = sk
        if present:
            all_events.append({
                "name": comp["name"],
                "comp": comp["competition"],
                "date": comp["date"],
                "fd": fd,
                "present": present,
            })

    shared_events = [e for e in all_events if len(e["present"]) >= 2]

    # =========================================================================
    # 1. SEASON OVERVIEW
    # =========================================================================
    section("1. SEASON OVERVIEW — Free Dance Scores")

    for ev in all_events:
        print(f"\n{ev['name']} ({ev['date']})")
        # Find the winner among ALL skaters
        all_skaters = ev["fd"]["skaters"]
        fd_winner_slug = max(all_skaters, key=lambda s: s["total_score"])["slug"]

        scores = []
        for slug in TARGETS:
            sk = ev["present"].get(slug)
            if sk:
                marker = " ** FD WINNER **" if slug == fd_winner_slug else ""
                scores.append((sk["total_score"], SHORT[slug], marker))
            else:
                scores.append((None, SHORT[slug], ""))

        for score, name, marker in sorted(scores, key=lambda x: -(x[0] or 0)):
            if score is not None:
                print(f"  {name:12s}  {score:7.2f}{marker}")
            else:
                print(f"  {name:12s}     DNS")

    # =========================================================================
    # 2. ELEMENT-BY-ELEMENT AT SHARED EVENTS
    # =========================================================================
    section("2. ELEMENT-BY-ELEMENT COMPARISON (shared events)")

    for ev in shared_events:
        subsection(f"{ev['name']} ({ev['date']})")
        present_slugs = sorted(ev["present"].keys(), key=lambda s: -ev["present"][s]["total_score"])

        # Header
        header = f"  {'Element':<22s}"
        for slug in present_slugs:
            header += f" | {SHORT[slug]:>20s}"
        print(header)
        print("  " + "-" * (22 + 23 * len(present_slugs)))

        team_tes = {slug: 0.0 for slug in present_slugs}

        # Find max elements across present skaters
        max_elems = max(len(ev["present"][s]["elements"]) for s in present_slugs)

        for i in range(max_elems):
            row = ""
            for slug in present_slugs:
                elems = ev["present"][slug]["elements"]
                if i < len(elems):
                    el = elems[i]
                    avg_goe = trimmed_mean_goe(el["goe"])
                    goe_val = goe_value(el["base_value"], avg_goe)
                    total = el["base_value"] + goe_val
                    team_tes[slug] += total
                    cell = f"{el['name'][:10]:>10s} {el['base_value']:5.2f}+{goe_val:+5.2f}"
                    row += f" | {cell:>20s}"
                else:
                    row += f" | {'—':>20s}"

            # Use first present skater's element name as label
            first_slug = present_slugs[0]
            elems0 = ev["present"][first_slug]["elements"]
            label = elems0[i]["name"][:20] if i < len(elems0) else f"Element {i+1}"
            print(f"  {label:<22s}{row}")

        # TES totals
        row = ""
        for slug in present_slugs:
            cell = f"{team_tes[slug]:7.2f}"
            row += f" | {cell:>20s}"
        print(f"  {'TES ESTIMATE':<22s}{row}")

    # =========================================================================
    # 3. PCS COMPARISON AT SHARED EVENTS
    # =========================================================================
    section("3. PCS COMPARISON (shared events)")

    for ev in shared_events:
        subsection(f"{ev['name']} ({ev['date']})")
        present_slugs = sorted(ev["present"].keys(), key=lambda s: -ev["present"][s]["total_score"])

        print(f"  {'Team':<16s} {'Composition':>12s} {'Presentation':>13s} {'Skt Skills':>11s} {'PCS Total':>10s}")
        print("  " + "-" * 65)

        for slug in present_slugs:
            sk = ev["present"][slug]
            pcs = sk["pcs_components"]
            judges = list(pcs.keys())
            comp_vals = [pcs[j]["composition"] for j in judges]
            pres_vals = [pcs[j]["presentation"] for j in judges]
            sk_vals = [pcs[j]["skating_skills"] for j in judges]

            avg_comp = mean(comp_vals)
            avg_pres = mean(pres_vals)
            avg_sk = mean(sk_vals)

            # PCS total from pcs_tally
            pcs_scores = [sk["pcs_tally"][j]["score"] for j in sk["pcs_tally"]]
            # Trimmed mean of PCS scores (drop high/low)
            sorted_pcs = sorted(pcs_scores)
            if len(sorted_pcs) >= 3:
                trimmed = sorted_pcs[1:-1]
            else:
                trimmed = sorted_pcs
            pcs_total = mean(trimmed) if trimmed else 0

            print(f"  {SHORT[slug]:<16s} {avg_comp:12.2f} {avg_pres:13.2f} {avg_sk:11.2f} {pcs_total:10.2f}")

    # =========================================================================
    # 4. JUDGE RANKING DISTRIBUTION
    # =========================================================================
    section("4. JUDGE RANKING DISTRIBUTION (shared events)")

    for ev in shared_events:
        subsection(f"{ev['name']} ({ev['date']})")
        present_slugs = sorted(ev["present"].keys(), key=lambda s: -ev["present"][s]["total_score"])

        print(f"  {'Team':<16s} {'#1':>5s} {'#2':>5s} {'#3':>5s} {'Other':>6s}")
        print("  " + "-" * 40)

        for slug in present_slugs:
            sk = ev["present"][slug]
            rank_counts = defaultdict(int)
            for judge_slug, js in sk["judge_scores"].items():
                rank_counts[js["rank"]] += 1

            r1 = rank_counts.get(1, 0)
            r2 = rank_counts.get(2, 0)
            r3 = rank_counts.get(3, 0)
            other = sum(v for k, v in rank_counts.items() if k > 3)
            print(f"  {SHORT[slug]:<16s} {r1:5d} {r2:5d} {r3:5d} {other:6d}")

    # =========================================================================
    # 5. OLYMPICS DEEP DIVE
    # =========================================================================
    section("5. OLYMPICS FREE DANCE DEEP DIVE")

    oly_ev = None
    for ev in all_events:
        if ev["comp"] == "oly":
            oly_ev = ev
            break

    if not oly_ev:
        print("  No Olympic FD data found.")
        return

    present_slugs = sorted(oly_ev["present"].keys(),
                           key=lambda s: -oly_ev["present"][s]["total_score"])

    # 5a. Final scores
    subsection("Final FD Scores")
    for slug in present_slugs:
        sk = oly_ev["present"][slug]
        print(f"  {TARGETS[slug]:<35s}  {sk['total_score']:7.2f}")

    diffs = []
    for i in range(len(present_slugs)):
        for j in range(i + 1, len(present_slugs)):
            s1, s2 = present_slugs[i], present_slugs[j]
            diff = oly_ev["present"][s1]["total_score"] - oly_ev["present"][s2]["total_score"]
            diffs.append((SHORT[s1], SHORT[s2], diff))
    print()
    for n1, n2, d in diffs:
        print(f"  {n1} leads {n2} by {d:.2f} pts")

    # 5b. Element-by-element
    subsection("Element-by-Element Breakdown")

    header = f"  {'#':<3s} {'Element':<14s}"
    for slug in present_slugs:
        header += f" | {SHORT[slug] + ' BV':>10s} {'GOE':>6s} {'Tot':>7s}"
    print(header)
    print("  " + "-" * (17 + 26 * len(present_slugs)))

    team_tes = {slug: 0.0 for slug in present_slugs}
    team_bv = {slug: 0.0 for slug in present_slugs}
    team_goe_val = {slug: 0.0 for slug in present_slugs}

    max_elems = max(len(oly_ev["present"][s]["elements"]) for s in present_slugs)

    for i in range(max_elems):
        row = f"  {i+1:<3d} "
        # Use first available element name
        label = "—"
        for slug in present_slugs:
            elems = oly_ev["present"][slug]["elements"]
            if i < len(elems):
                label = elems[i]["name"][:13]
                break

        row += f"{label:<14s}"

        for slug in present_slugs:
            elems = oly_ev["present"][slug]["elements"]
            if i < len(elems):
                el = elems[i]
                avg_goe = trimmed_mean_goe(el["goe"])
                goe_val = goe_value(el["base_value"], avg_goe)
                total = el["base_value"] + goe_val
                team_tes[slug] += total
                team_bv[slug] += el["base_value"]
                team_goe_val[slug] += goe_val
                row += f" | {el['base_value']:10.2f} {goe_val:+6.2f} {total:7.2f}"
            else:
                row += f" | {'—':>10s} {'—':>6s} {'—':>7s}"

        print(row)

    # TES summary
    print()
    row = f"  {'':3s} {'TES ESTIMATE':<14s}"
    for slug in present_slugs:
        row += f" | {team_bv[slug]:10.2f} {team_goe_val[slug]:+6.2f} {team_tes[slug]:7.2f}"
    print(row)

    # 5c. PCS deep dive
    subsection("PCS Component Scores (all judges)")

    for slug in present_slugs:
        sk = oly_ev["present"][slug]
        pcs = sk["pcs_components"]
        judges = list(pcs.keys())

        print(f"\n  {TARGETS[slug]}")
        print(f"    {'Judge':<25s} {'Comp':>6s} {'Pres':>6s} {'SkSk':>6s}")
        print("    " + "-" * 45)
        for j in judges:
            jname = j.replace("_", " ").title()[:24]
            print(f"    {jname:<25s} {pcs[j]['composition']:6.2f} {pcs[j]['presentation']:6.2f} {pcs[j]['skating_skills']:6.2f}")

        comp_vals = [pcs[j]["composition"] for j in judges]
        pres_vals = [pcs[j]["presentation"] for j in judges]
        sk_vals = [pcs[j]["skating_skills"] for j in judges]
        print(f"    {'AVERAGE':<25s} {mean(comp_vals):6.2f} {mean(pres_vals):6.2f} {mean(sk_vals):6.2f}")

    # 5d. PCS comparison summary
    subsection("PCS Summary Comparison")
    print(f"  {'Team':<16s} {'Avg Comp':>9s} {'Avg Pres':>9s} {'Avg SkSk':>9s} {'PCS(trimmed)':>13s}")
    print("  " + "-" * 60)

    pcs_totals = {}
    for slug in present_slugs:
        sk = oly_ev["present"][slug]
        pcs = sk["pcs_components"]
        judges = list(pcs.keys())
        avg_comp = mean([pcs[j]["composition"] for j in judges])
        avg_pres = mean([pcs[j]["presentation"] for j in judges])
        avg_sk = mean([pcs[j]["skating_skills"] for j in judges])

        pcs_scores = [sk["pcs_tally"][j]["score"] for j in sk["pcs_tally"]]
        sorted_pcs = sorted(pcs_scores)
        if len(sorted_pcs) >= 3:
            trimmed = sorted_pcs[1:-1]
        else:
            trimmed = sorted_pcs
        pcs_total = mean(trimmed)
        pcs_totals[slug] = pcs_total

        print(f"  {SHORT[slug]:<16s} {avg_comp:9.2f} {avg_pres:9.2f} {avg_sk:9.2f} {pcs_total:13.2f}")

    # 5e. Judge-by-judge rankings at Olympics
    subsection("Judge-by-Judge Rankings at Olympics")

    judges = list(oly_ev["present"][present_slugs[0]]["judge_scores"].keys())
    print(f"  {'Judge':<25s}", end="")
    for slug in present_slugs:
        print(f" | {SHORT[slug]:>10s}", end="")
    print()
    print("  " + "-" * (25 + 13 * len(present_slugs)))

    for j in judges:
        jname = j.replace("_", " ").title()[:24]
        print(f"  {jname:<25s}", end="")
        for slug in present_slugs:
            sk = oly_ev["present"][slug]
            js = sk["judge_scores"][j]
            print(f" | #{js['rank']:d} {js['score']:6.2f}", end="")
        print()

    # 5f. What determined the outcome?
    subsection("What Determined the Olympic Outcome?")

    s1, s2, s3 = present_slugs[0], present_slugs[1], present_slugs[2]
    total_diff_12 = oly_ev["present"][s1]["total_score"] - oly_ev["present"][s2]["total_score"]
    tes_diff_12 = team_tes[s1] - team_tes[s2]
    pcs_diff_12 = pcs_totals[s1] - pcs_totals[s2]

    total_diff_23 = oly_ev["present"][s2]["total_score"] - oly_ev["present"][s3]["total_score"]
    tes_diff_23 = team_tes[s2] - team_tes[s3]
    pcs_diff_23 = pcs_totals[s2] - pcs_totals[s3]

    print(f"\n  {SHORT[s1]} vs {SHORT[s2]}:")
    print(f"    Total difference:      {total_diff_12:+.2f}")
    print(f"    TES estimate diff:     {tes_diff_12:+.2f}")
    print(f"    PCS trimmed mean diff: {pcs_diff_12:+.2f}")

    print(f"\n  {SHORT[s2]} vs {SHORT[s3]}:")
    print(f"    Total difference:      {total_diff_23:+.2f}")
    print(f"    TES estimate diff:     {tes_diff_23:+.2f}")
    print(f"    PCS trimmed mean diff: {pcs_diff_23:+.2f}")

    # Count judges who had each team 1st
    print(f"\n  Judge placements (FD only):")
    for slug in present_slugs:
        sk = oly_ev["present"][slug]
        r1 = sum(1 for j in sk["judge_scores"].values() if j["rank"] == 1)
        print(f"    {SHORT[slug]}: {r1}/9 judges ranked them #1")

    print()


if __name__ == "__main__":
    main()
