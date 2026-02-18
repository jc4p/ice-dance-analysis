"""
Compare Madison Chock / Evan Bates rhythm dance scoring:
  Team Event (olyt) = 91.06
  Individual Event (oly) = 89.72
  Drop = 1.34 points

Where did the 1.34-point drop come from?
"""

import json
from pathlib import Path

DATA = Path("data/2526_detailed_scores.json")


def load():
    with open(DATA) as f:
        data = json.load(f)
    comps = {}
    for comp in data:
        if comp["competition"] in ("olyt", "oly"):
            seg = comp["segments"]["rhythm_dance"]
            judges = seg["judges"]
            skater = next(
                s for s in seg["skaters"] if s["slug"] == "madison_chock_evan_bates"
            )
            comps[comp["competition"]] = {
                "name": comp["name"],
                "judges": judges,
                "skater": skater,
            }
    return comps


def calc_trimmed_mean(values):
    """ISU trimmed mean: drop highest and lowest, average the rest."""
    if len(values) <= 2:
        return sum(values) / len(values)
    s = sorted(values)
    trimmed = s[1:-1]
    return sum(trimmed) / len(trimmed)


def calc_goe_points(base_value, avg_goe):
    """Each GOE grade is worth 10% of base value."""
    return round(base_value * avg_goe * 0.10, 2)


def section(title):
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}")


def main():
    comps = load()
    team = comps["olyt"]
    indv = comps["oly"]

    team_sk = team["skater"]
    indv_sk = indv["skater"]

    print(f"Team Event RD:       {team_sk['total_score']}")
    print(f"Individual Event RD: {indv_sk['total_score']}")
    print(f"Difference:          {round(team_sk['total_score'] - indv_sk['total_score'], 2)} (team - indv)")

    # =========================================================================
    # 1. JUDGE PANELS
    # =========================================================================
    section("1. JUDGE PANELS")

    team_judges = {j["slug"]: j for j in team["judges"]}
    indv_judges = {j["slug"]: j for j in indv["judges"]}

    team_slugs = set(team_judges.keys())
    indv_slugs = set(indv_judges.keys())
    shared = team_slugs & indv_slugs
    only_team = team_slugs - indv_slugs
    only_indv = indv_slugs - team_slugs

    print(f"\n{'Judge':<35} {'Country':<8} {'Team?':<7} {'Indv?':<7}")
    print("-" * 60)
    all_slugs = sorted(team_slugs | indv_slugs)
    for slug in all_slugs:
        j = team_judges.get(slug) or indv_judges.get(slug)
        in_team = "YES" if slug in team_slugs else ""
        in_indv = "YES" if slug in indv_slugs else ""
        print(f"{j['name']:<35} {j['country']:<8} {in_team:<7} {in_indv:<7}")

    print(f"\nShared judges ({len(shared)}): {', '.join(sorted(shared))}")
    print(f"Team only ({len(only_team)}):    {', '.join(sorted(only_team))}")
    print(f"Indv only ({len(only_indv)}):    {', '.join(sorted(only_indv))}")

    # =========================================================================
    # 2. ELEMENT-BY-ELEMENT COMPARISON
    # =========================================================================
    section("2. ELEMENT-BY-ELEMENT COMPARISON")

    team_elems = team_sk["elements"]
    indv_elems = indv_sk["elements"]

    # Compute TES for each
    team_tes = 0.0
    indv_tes = 0.0

    print(f"\n{'#':<3} {'Team Element':<22} {'BV':>6} {'AvgGOE':>7} {'GOEpts':>7} {'Total':>7}   "
          f"{'Indv Element':<22} {'BV':>6} {'AvgGOE':>7} {'GOEpts':>7} {'Total':>7}   {'Diff':>6}")
    print("-" * 140)

    for i in range(max(len(team_elems), len(indv_elems))):
        te = team_elems[i] if i < len(team_elems) else None
        ie = indv_elems[i] if i < len(indv_elems) else None

        if te:
            t_goe_vals = list(te["goe"].values())
            t_avg_goe = calc_trimmed_mean(t_goe_vals)
            t_goe_pts = calc_goe_points(te["base_value"], t_avg_goe)
            t_total = round(te["base_value"] + t_goe_pts, 2)
            team_tes += t_total
        if ie:
            i_goe_vals = list(ie["goe"].values())
            i_avg_goe = calc_trimmed_mean(i_goe_vals)
            i_goe_pts = calc_goe_points(ie["base_value"], i_avg_goe)
            i_total = round(ie["base_value"] + i_goe_pts, 2)
            indv_tes += i_total

        if te and ie:
            diff = round(t_total - i_total, 2)
            print(f"{i+1:<3} {te['name']:<22} {te['base_value']:>6.2f} {t_avg_goe:>7.2f} {t_goe_pts:>7.2f} {t_total:>7.2f}   "
                  f"{ie['name']:<22} {ie['base_value']:>6.2f} {i_avg_goe:>7.2f} {i_goe_pts:>7.2f} {i_total:>7.2f}   {diff:>+6.2f}")
        elif te:
            print(f"{i+1:<3} {te['name']:<22} {te['base_value']:>6.2f} {t_avg_goe:>7.2f} {t_goe_pts:>7.2f} {t_total:>7.2f}   "
                  f"{'(no element)':<22}")
        elif ie:
            print(f"{i+1:<3} {'(no element)':<22} {'':>6} {'':>7} {'':>7} {'':>7}   "
                  f"{ie['name']:<22} {ie['base_value']:>6.2f} {i_avg_goe:>7.2f} {i_goe_pts:>7.2f} {i_total:>7.2f}")

    print(f"\n    {'Team TES (computed):':<30} {team_tes:.2f}")
    print(f"    {'Individual TES (computed):':<30} {indv_tes:.2f}")
    print(f"    {'TES difference:':<30} {round(team_tes - indv_tes, 2):+.2f}")

    # GOE detail per judge for each element
    print("\n--- GOE per judge per element ---")
    for i in range(max(len(team_elems), len(indv_elems))):
        te = team_elems[i] if i < len(team_elems) else None
        ie = indv_elems[i] if i < len(indv_elems) else None

        t_name = te["name"] if te else "(none)"
        i_name = ie["name"] if ie else "(none)"
        print(f"\n  Element {i+1}: Team={t_name}, Indv={i_name}")

        # Show shared judges GOEs
        if te and ie:
            # All judges for both
            t_judges = sorted(te["goe"].keys())
            i_judges = sorted(ie["goe"].keys())
            all_j = sorted(set(t_judges) | set(i_judges))

            print(f"    {'Judge':<30} {'Team GOE':>9} {'Indv GOE':>9} {'Diff':>6}")
            print(f"    {'-'*56}")
            for j in all_j:
                tg = te["goe"].get(j, "—")
                ig = ie["goe"].get(j, "—")
                if isinstance(tg, (int, float)) and isinstance(ig, (int, float)):
                    d = tg - ig
                    print(f"    {j:<30} {tg:>9} {ig:>9} {d:>+6}")
                else:
                    print(f"    {j:<30} {str(tg):>9} {str(ig):>9}")

    # =========================================================================
    # 3. PCS COMPARISON
    # =========================================================================
    section("3. PCS COMPONENT COMPARISON (per judge)")

    team_pcs = team_sk["pcs_components"]
    indv_pcs = indv_sk["pcs_components"]

    all_pcs_judges = sorted(set(list(team_pcs.keys()) + list(indv_pcs.keys())))
    components = ["composition", "presentation", "skating_skills"]

    for comp_name in components:
        print(f"\n  --- {comp_name.upper()} ---")
        print(f"    {'Judge':<30} {'Team':>6} {'Indv':>6} {'Diff':>6}")
        print(f"    {'-'*50}")
        t_vals = []
        i_vals = []
        for j in all_pcs_judges:
            tv = team_pcs.get(j, {}).get(comp_name, "—")
            iv = indv_pcs.get(j, {}).get(comp_name, "—")
            if isinstance(tv, (int, float)):
                t_vals.append(tv)
            if isinstance(iv, (int, float)):
                i_vals.append(iv)
            if isinstance(tv, (int, float)) and isinstance(iv, (int, float)):
                d = round(tv - iv, 2)
                print(f"    {j:<30} {tv:>6.2f} {iv:>6.2f} {d:>+6.2f}")
            else:
                print(f"    {j:<30} {str(tv):>6} {str(iv):>6}")
        if t_vals and i_vals:
            t_avg = calc_trimmed_mean(t_vals)
            i_avg = calc_trimmed_mean(i_vals)
            print(f"    {'TRIMMED MEAN':<30} {t_avg:>6.2f} {i_avg:>6.2f} {round(t_avg - i_avg, 2):>+6.2f}")

    # Compute PCS totals
    # PCS = (sum of trimmed means of each component) * factor
    # For RD ice dance factor = 0.80 per component? Let's compute from the data
    team_pcs_trimmed = {}
    indv_pcs_trimmed = {}
    for comp_name in components:
        t_vals = [team_pcs[j][comp_name] for j in team_pcs if comp_name in team_pcs[j]]
        i_vals = [indv_pcs[j][comp_name] for j in indv_pcs if comp_name in indv_pcs[j]]
        team_pcs_trimmed[comp_name] = calc_trimmed_mean(t_vals)
        indv_pcs_trimmed[comp_name] = calc_trimmed_mean(i_vals)

    # The PCS factor for ice dance RD: total_pcs = factor * sum(trimmed_means)
    # From official: each component has factor 1.0 for RD, then multiply by 0.80
    # Actually: PCS = (sum of trimmed averages) * factor. For RD ice dance factor = 4/3 per component?
    # Let's just back-calculate from the data
    team_pcs_sum = sum(team_pcs_trimmed.values())
    indv_pcs_sum = sum(indv_pcs_trimmed.values())

    # Get actual PCS from tally
    team_pcs_scores = [team_sk["pcs_tally"][j]["score"] for j in team_sk["pcs_tally"]]
    indv_pcs_scores = [indv_sk["pcs_tally"][j]["score"] for j in indv_sk["pcs_tally"]]
    team_pcs_total = calc_trimmed_mean(team_pcs_scores)
    indv_pcs_total = calc_trimmed_mean(indv_pcs_scores)

    print(f"\n  PCS Component Trimmed Means:")
    print(f"    {'Component':<20} {'Team':>8} {'Indv':>8} {'Diff':>8}")
    print(f"    {'-'*46}")
    for c in components:
        d = round(team_pcs_trimmed[c] - indv_pcs_trimmed[c], 2)
        print(f"    {c:<20} {team_pcs_trimmed[c]:>8.2f} {indv_pcs_trimmed[c]:>8.2f} {d:>+8.2f}")
    print(f"    {'SUM':<20} {team_pcs_sum:>8.2f} {indv_pcs_sum:>8.2f} {round(team_pcs_sum - indv_pcs_sum, 2):>+8.2f}")

    # =========================================================================
    # 4. PCS TALLY PER JUDGE
    # =========================================================================
    section("4. PCS TALLY PER JUDGE")

    team_tally = team_sk["pcs_tally"]
    indv_tally = indv_sk["pcs_tally"]
    all_tally_judges = sorted(set(list(team_tally.keys()) + list(indv_tally.keys())))

    print(f"\n    {'Judge':<30} {'Team Score':>10} {'Team Rank':>10} {'Indv Score':>10} {'Indv Rank':>10} {'Score Diff':>10}")
    print(f"    {'-'*82}")
    for j in all_tally_judges:
        tt = team_tally.get(j, {})
        it = indv_tally.get(j, {})
        ts = tt.get("score", "—")
        tr = tt.get("rank", "—")
        is_ = it.get("score", "—")
        ir = it.get("rank", "—")
        if isinstance(ts, (int, float)) and isinstance(is_, (int, float)):
            d = round(ts - is_, 2)
            print(f"    {j:<30} {ts:>10.2f} {tr:>10} {is_:>10.2f} {ir:>10} {d:>+10.2f}")
        else:
            print(f"    {j:<30} {str(ts):>10} {str(tr):>10} {str(is_):>10} {str(ir):>10}")

    print(f"\n    Team PCS (trimmed mean of tally scores): {team_pcs_total:.2f}")
    print(f"    Indv PCS (trimmed mean of tally scores): {indv_pcs_total:.2f}")
    print(f"    PCS difference: {round(team_pcs_total - indv_pcs_total, 2):+.2f}")

    # =========================================================================
    # 5. JUDGE TOTAL SCORES AND RANKS
    # =========================================================================
    section("5. JUDGE TOTAL SCORES AND RANKS")

    team_js = team_sk["judge_scores"]
    indv_js = indv_sk["judge_scores"]
    all_js_judges = sorted(set(list(team_js.keys()) + list(indv_js.keys())))

    print(f"\n    {'Judge':<30} {'Team Score':>10} {'Team Rank':>10} {'Indv Score':>10} {'Indv Rank':>10} {'Score Diff':>10}")
    print(f"    {'-'*82}")
    for j in all_js_judges:
        tt = team_js.get(j, {})
        it = indv_js.get(j, {})
        ts = tt.get("score", "—")
        tr = tt.get("rank", "—")
        is_ = it.get("score", "—")
        ir = it.get("rank", "—")
        if isinstance(ts, (int, float)) and isinstance(is_, (int, float)):
            d = round(ts - is_, 2)
            print(f"    {j:<30} {ts:>10.2f} {tr:>10} {is_:>10.2f} {ir:>10} {d:>+10.2f}")
        else:
            print(f"    {j:<30} {str(ts):>10} {str(tr):>10} {str(is_):>10} {str(ir):>10}")

    # =========================================================================
    # 6. WHERE DID THE 1.34-POINT DROP COME FROM?
    # =========================================================================
    section("6. BREAKDOWN: WHERE DID THE 1.34-POINT DROP COME FROM?")

    tes_diff = round(team_tes - indv_tes, 2)
    pcs_diff = round(team_pcs_total - indv_pcs_total, 2)
    total_diff = round(team_sk["total_score"] - indv_sk["total_score"], 2)

    print(f"\n    Total score diff (team - indv):  {total_diff:+.2f}")
    print(f"    TES diff (computed):             {tes_diff:+.2f}")
    print(f"    PCS diff (from tally):           {pcs_diff:+.2f}")
    print(f"    TES + PCS diff:                  {round(tes_diff + pcs_diff, 2):+.2f}")
    print(f"    Residual (deductions etc):       {round(total_diff - tes_diff - pcs_diff, 2):+.2f}")

    # Biggest element drops
    print("\n    Element-level drops (team - indv):")
    elem_diffs = []
    for i in range(max(len(team_elems), len(indv_elems))):
        te = team_elems[i] if i < len(team_elems) else None
        ie = indv_elems[i] if i < len(indv_elems) else None
        if te and ie:
            t_goe_vals = list(te["goe"].values())
            t_avg = calc_trimmed_mean(t_goe_vals)
            t_pts = calc_goe_points(te["base_value"], t_avg)
            t_total = te["base_value"] + t_pts

            i_goe_vals = list(ie["goe"].values())
            i_avg = calc_trimmed_mean(i_goe_vals)
            i_pts = calc_goe_points(ie["base_value"], i_avg)
            i_total = ie["base_value"] + i_pts

            bv_diff = round(te["base_value"] - ie["base_value"], 2)
            goe_diff = round(t_pts - i_pts, 2)
            total_d = round(t_total - i_total, 2)
            elem_diffs.append((te["name"], ie["name"], bv_diff, goe_diff, total_d))

    elem_diffs.sort(key=lambda x: x[4])
    print(f"    {'Team Elem':<22} {'Indv Elem':<22} {'BV Diff':>8} {'GOE Diff':>9} {'Total Diff':>10}")
    print(f"    {'-'*73}")
    for t_name, i_name, bv_d, goe_d, tot_d in elem_diffs:
        print(f"    {t_name:<22} {i_name:<22} {bv_d:>+8.2f} {goe_d:>+9.2f} {tot_d:>+10.2f}")

    # PCS component drops
    print("\n    PCS component drops (team - indv, trimmed means):")
    for c in components:
        d = round(team_pcs_trimmed[c] - indv_pcs_trimmed[c], 2)
        # Factor for RD ice dance: each component has factor 4/3 = 1.333...
        # Actually let's back-compute: PCS total / sum(trimmed means)
        if team_pcs_sum > 0:
            factor = team_pcs_total / team_pcs_sum
        else:
            factor = 1.0
        weighted_d = round(d * factor, 2)
        print(f"      {c:<20} raw diff: {d:>+.2f}  (weighted ~{weighted_d:>+.2f})")

    print(f"\n    PCS factor (back-computed): {team_pcs_total / team_pcs_sum:.4f}" if team_pcs_sum else "")

    # =========================================================================
    # 7. SHARED JUDGES ANALYSIS
    # =========================================================================
    section("7. SHARED JUDGES: HOW DID THEIR SCORING CHANGE?")

    if not shared:
        print("\n    No judges served on both panels.")
    else:
        print(f"\n    {len(shared)} judges served on both panels: {', '.join(sorted(shared))}")

        for j in sorted(shared):
            j_display = team_judges[j]["name"]
            print(f"\n    --- {j_display} ({j}) ---")

            # Total scores
            t_total_score = team_js.get(j, {}).get("score", "—")
            i_total_score = indv_js.get(j, {}).get("score", "—")
            if isinstance(t_total_score, (int, float)) and isinstance(i_total_score, (int, float)):
                print(f"      Total: Team {t_total_score:.2f} vs Indv {i_total_score:.2f} (diff {round(t_total_score - i_total_score, 2):+.2f})")

            # PCS tally
            t_pcs = team_tally.get(j, {}).get("score", "—")
            i_pcs = indv_tally.get(j, {}).get("score", "—")
            if isinstance(t_pcs, (int, float)) and isinstance(i_pcs, (int, float)):
                print(f"      PCS tally: Team {t_pcs:.2f} vs Indv {i_pcs:.2f} (diff {round(t_pcs - i_pcs, 2):+.2f})")

            # PCS components
            t_comp = team_pcs.get(j, {})
            i_comp = indv_pcs.get(j, {})
            if t_comp and i_comp:
                for c in components:
                    tv = t_comp.get(c, "—")
                    iv = i_comp.get(c, "—")
                    if isinstance(tv, (int, float)) and isinstance(iv, (int, float)):
                        print(f"      {c}: Team {tv:.2f} vs Indv {iv:.2f} (diff {round(tv - iv, 2):+.2f})")

            # GOE per element
            print(f"      Element GOEs:")
            for i_idx in range(max(len(team_elems), len(indv_elems))):
                te = team_elems[i_idx] if i_idx < len(team_elems) else None
                ie = indv_elems[i_idx] if i_idx < len(indv_elems) else None
                t_name = te["name"] if te else "—"
                i_name = ie["name"] if ie else "—"
                tg = te["goe"].get(j, "—") if te else "—"
                ig = ie["goe"].get(j, "—") if ie else "—"
                if isinstance(tg, (int, float)) and isinstance(ig, (int, float)):
                    print(f"        {t_name:<22} / {i_name:<22}: Team {tg:>+2} vs Indv {ig:>+2} (diff {tg - ig:>+2})")
                else:
                    print(f"        {t_name:<22} / {i_name:<22}: Team {str(tg):>3} vs Indv {str(ig):>3}")


if __name__ == "__main__":
    main()
