"""
RD Team→Individual Scoring Asymmetry: MCE vs FBG

MCE RD dropped from 91.06 (team) to 89.72 (individual) = -1.34
FBG RD went from 89.98 (team) to 90.18 (individual) = +0.20
7 of 9 judges overlap between panels.

Did judges score the individual RD more harshly for MCE than for FBG,
despite performing the same dance 3 days apart at the same venue?
"""

import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# ── Config ────────────────────────────────────────────────────────────────

DATA_FILE = Path("data/2526_detailed_scores.json")
PLOT_DIR = Path("output/plots")

MCE = "madison_chock_evan_bates"
FBG = "laurence_fournier_beaudry_guillaume_cizeron"

NAMES = {MCE: "Chock/Bates (USA)", FBG: "Fournier-Beaudry/Cizeron (FRA)"}
SHORT = {MCE: "MCE", FBG: "FBG"}

# Control group: other teams who competed in RD at both olyt and oly
CONTROL = {
    "charlene_guignard_marco_fabbri": "Guignard/Fabbri (ITA)",
    "piper_gilles_paul_poirier": "Gilles/Poirier (CAN)",
    "lilah_fear_lewis_gibson": "Fear/Gibson (GBR)",
    "diana_davis_gleb_smolkin": "Davis/Smolkin (GEO)",
    "shiyue_wang_xinyu_liu": "Wang/Liu (CHN)",
    "marjorie_lajoie_zachary_lagha": "Lajoie/Lagha (CAN)",
    "hannah_lim_ye_quan": "Lim/Quan (MAS)",
}
CONTROL_SHORT = {
    "charlene_guignard_marco_fabbri": "GUF",
    "piper_gilles_paul_poirier": "GPP",
    "lilah_fear_lewis_gibson": "FEG",
    "diana_davis_gleb_smolkin": "DAS",
    "shiyue_wang_xinyu_liu": "WAL",
    "marjorie_lajoie_zachary_lagha": "LAL",
    "hannah_lim_ye_quan": "LIQ",
}

EVENTS = ["olyt", "oly"]
EVENT_LABELS = {"olyt": "Team Event", "oly": "Individual"}


# ── Helpers ───────────────────────────────────────────────────────────────


def trimmed_mean(values):
    s = sorted(values)
    if len(s) >= 3:
        s = s[1:-1]
    return mean(s)


def section(title):
    print(f"\n{'=' * 90}")
    print(f"  {title}")
    print("=" * 90)


def subsection(title):
    print(f"\n--- {title} ---")


# ── Data loading ──────────────────────────────────────────────────────────


def load_data():
    with open(DATA_FILE) as f:
        all_comps = json.load(f)
    comps = {}
    for c in all_comps:
        if c["competition"] in EVENTS:
            comps[c["competition"]] = c
    assert len(comps) == 2, f"Expected 2 events, got {list(comps.keys())}"
    return comps


def get_rd(comp):
    return comp["segments"]["rhythm_dance"]


def get_skater(rd, slug):
    for s in rd["skaters"]:
        if s["slug"] == slug:
            return s
    return None


# ── Main ──────────────────────────────────────────────────────────────────


def main():
    comps = load_data()
    rds = {ev: get_rd(comps[ev]) for ev in EVENTS}
    panels = {ev: {j["slug"]: j for j in rds[ev]["judges"]} for ev in EVENTS}

    # Extract MCE and FBG at both events
    skaters = {}
    for slug in [MCE, FBG]:
        for ev in EVENTS:
            sk = get_skater(rds[ev], slug)
            assert sk is not None, f"{SHORT.get(slug, slug)} not found in {ev} RD"
            skaters[(slug, ev)] = sk

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 0: HEADLINE
    # ══════════════════════════════════════════════════════════════════════
    print("RD TEAM→INDIVIDUAL SCORING ASYMMETRY: MCE vs FBG")
    print("=" * 90)

    for slug in [MCE, FBG]:
        team_s = skaters[(slug, "olyt")]["total_score"]
        indv_s = skaters[(slug, "oly")]["total_score"]
        print(f"  {NAMES[slug]:40s}  Team: {team_s:.2f}  Indv: {indv_s:.2f}  Δ: {indv_s - team_s:+.2f}")

    mce_drop = skaters[(MCE, "oly")]["total_score"] - skaters[(MCE, "olyt")]["total_score"]
    fbg_drop = skaters[(FBG, "oly")]["total_score"] - skaters[(FBG, "olyt")]["total_score"]
    print(f"\n  MCE change: {mce_drop:+.2f}  |  FBG change: {fbg_drop:+.2f}  |  Differential: {mce_drop - fbg_drop:+.2f}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 1: PANEL COMPOSITION
    # ══════════════════════════════════════════════════════════════════════
    section("1. PANEL COMPOSITION")

    team_slugs = set(panels["olyt"].keys())
    indv_slugs = set(panels["oly"].keys())
    shared = sorted(team_slugs & indv_slugs)
    only_team = sorted(team_slugs - indv_slugs)
    only_indv = sorted(indv_slugs - team_slugs)

    for ev in EVENTS:
        print(f"\n  {EVENT_LABELS[ev]} panel:")
        for j in rds[ev]["judges"]:
            shared_mark = " *" if j["slug"] in (team_slugs & indv_slugs) else ""
            print(f"    {j['name']:35s} ({j['country']}){shared_mark}")

    print(f"\n  Shared judges ({len(shared)}): {len(shared)} of 9")
    print(f"  Left panel  ({len(only_team)}): {', '.join(panels['olyt'][s]['name'] + ' (' + panels['olyt'][s]['country'] + ')' for s in only_team)}")
    print(f"  Joined panel ({len(only_indv)}): {', '.join(panels['oly'][s]['name'] + ' (' + panels['oly'][s]['country'] + ')' for s in only_indv)}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 2: REPEAT JUDGE ANALYSIS (7 shared judges)
    # ══════════════════════════════════════════════════════════════════════
    section("2. REPEAT JUDGE ANALYSIS — Per-Judge Total Score Shifts")

    subsection("Per-judge total scores: MCE and FBG at both events")
    print(f"  {'Judge':30s} {'Ctry':>4}  {'MCE Team':>8} {'MCE Indv':>8} {'MCE Δ':>6}  {'FBG Team':>8} {'FBG Indv':>8} {'FBG Δ':>6}  {'Diff Δ':>7}")
    print(f"  {'-' * 105}")

    judge_mce_shifts = {}
    judge_fbg_shifts = {}
    judge_diff_shifts = {}

    for jslug in shared:
        j = panels["olyt"][jslug]
        mce_team = skaters[(MCE, "olyt")]["judge_scores"][jslug]["score"]
        mce_indv = skaters[(MCE, "oly")]["judge_scores"][jslug]["score"]
        fbg_team = skaters[(FBG, "olyt")]["judge_scores"][jslug]["score"]
        fbg_indv = skaters[(FBG, "oly")]["judge_scores"][jslug]["score"]

        mce_d = mce_indv - mce_team
        fbg_d = fbg_indv - fbg_team
        # Differential shift: positive = judge moved MORE toward FBG at individual
        # (MCE drop - FBG drop), or equivalently, MCE Δ - FBG Δ
        diff_d = mce_d - fbg_d

        judge_mce_shifts[jslug] = mce_d
        judge_fbg_shifts[jslug] = fbg_d
        judge_diff_shifts[jslug] = diff_d

        print(f"  {j['name']:30s} {j['country']:>4}  {mce_team:8.2f} {mce_indv:8.2f} {mce_d:+6.2f}  "
              f"{fbg_team:8.2f} {fbg_indv:8.2f} {fbg_d:+6.2f}  {diff_d:+7.2f}")

    avg_mce_shift = mean(judge_mce_shifts.values())
    avg_fbg_shift = mean(judge_fbg_shifts.values())
    avg_diff_shift = mean(judge_diff_shifts.values())
    print(f"\n  {'AVERAGE':30s} {'':>4}  {'':>8} {'':>8} {avg_mce_shift:+6.2f}  "
          f"{'':>8} {'':>8} {avg_fbg_shift:+6.2f}  {avg_diff_shift:+7.2f}")

    print(f"\n  Interpretation: Diff Δ < 0 means the judge moved AGAINST MCE relative to FBG.")
    print(f"  Average differential shift among repeat judges: {avg_diff_shift:+.2f}")

    # MCE-FBG gap at each event per judge
    subsection("MCE-FBG gap per repeat judge at each event")
    print(f"  {'Judge':30s} {'Ctry':>4}  {'Team MCE-FBG':>12} {'Indv MCE-FBG':>12} {'Gap Change':>10}")
    print(f"  {'-' * 75}")

    for jslug in shared:
        j = panels["olyt"][jslug]
        team_gap = skaters[(MCE, "olyt")]["judge_scores"][jslug]["score"] - skaters[(FBG, "olyt")]["judge_scores"][jslug]["score"]
        indv_gap = skaters[(MCE, "oly")]["judge_scores"][jslug]["score"] - skaters[(FBG, "oly")]["judge_scores"][jslug]["score"]
        gap_change = indv_gap - team_gap
        print(f"  {j['name']:30s} {j['country']:>4}  {team_gap:+12.2f} {indv_gap:+12.2f} {gap_change:+10.2f}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 3: ELEMENT-BY-ELEMENT GOE COMPARISON FOR REPEAT JUDGES
    # ══════════════════════════════════════════════════════════════════════
    section("3. ELEMENT-BY-ELEMENT GOE — REPEAT JUDGES")

    for slug in [MCE, FBG]:
        team_elems = skaters[(slug, "olyt")]["elements"]
        indv_elems = skaters[(slug, "oly")]["elements"]

        subsection(f"{NAMES[slug]} — Element GOE Changes")
        print(f"  {'#':>2} {'Team Element':>18} {'Indv Element':>18} {'BV':>5}  ", end="")
        print(f"{'Judge':>25}  {'Team GOE':>8} {'Indv GOE':>8} {'Δ':>4}")

        for i in range(max(len(team_elems), len(indv_elems))):
            te = team_elems[i] if i < len(team_elems) else None
            ie = indv_elems[i] if i < len(indv_elems) else None

            t_name = te["name"] if te else "—"
            i_name = ie["name"] if ie else "—"
            bv = te["base_value"] if te else (ie["base_value"] if ie else 0)

            # Compute per-judge GOE shifts for shared judges
            judge_shifts = []
            for jslug in shared:
                tg = te["goe"].get(jslug) if te else None
                ig = ie["goe"].get(jslug) if ie else None
                if tg is not None and ig is not None:
                    judge_shifts.append((jslug, tg, ig, ig - tg))

            # Print first line with element info
            if judge_shifts:
                js = judge_shifts[0]
                j = panels["olyt"][js[0]]
                print(f"  {i+1:>2} {t_name:>18} {i_name:>18} {bv:>5.2f}  "
                      f"{j['name']:>25}  {js[1]:>+8d} {js[2]:>+8d} {js[3]:>+4d}")
                for js in judge_shifts[1:]:
                    j = panels["olyt"][js[0]]
                    print(f"  {'':>2} {'':>18} {'':>18} {'':>5}  "
                          f"{j['name']:>25}  {js[1]:>+8d} {js[2]:>+8d} {js[3]:>+4d}")
            else:
                print(f"  {i+1:>2} {t_name:>18} {i_name:>18} {bv:>5.2f}")

            # Average shift for this element
            if judge_shifts:
                avg_shift = mean([s[3] for s in judge_shifts])
                print(f"  {'':>2} {'':>18} {'':>18} {'':>5}  "
                      f"{'AVG':>25}  {'':>8} {'':>8} {avg_shift:>+.1f}")

    # Aggregate: total GOE shift per repeat judge for MCE vs FBG
    subsection("Total GOE shift per repeat judge: MCE vs FBG")
    print(f"  {'Judge':30s} {'Ctry':>4}  {'MCE GOE Δ':>9} {'FBG GOE Δ':>9} {'Diff':>6}")
    print(f"  {'-' * 65}")

    for jslug in shared:
        j = panels["olyt"][jslug]
        mce_goe_shift = 0
        fbg_goe_shift = 0
        for slug, label in [(MCE, "MCE"), (FBG, "FBG")]:
            team_elems = skaters[(slug, "olyt")]["elements"]
            indv_elems = skaters[(slug, "oly")]["elements"]
            shift = 0
            for i in range(min(len(team_elems), len(indv_elems))):
                tg = team_elems[i]["goe"].get(jslug)
                ig = indv_elems[i]["goe"].get(jslug)
                if tg is not None and ig is not None:
                    shift += ig - tg
            if slug == MCE:
                mce_goe_shift = shift
            else:
                fbg_goe_shift = shift

        diff = mce_goe_shift - fbg_goe_shift
        print(f"  {j['name']:30s} {j['country']:>4}  {mce_goe_shift:>+9d} {fbg_goe_shift:>+9d} {diff:>+6d}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 4: PCS COMPONENT COMPARISON FOR REPEAT JUDGES
    # ══════════════════════════════════════════════════════════════════════
    section("4. PCS COMPONENT COMPARISON — REPEAT JUDGES")

    components = ["composition", "presentation", "skating_skills"]

    for slug in [MCE, FBG]:
        subsection(f"{NAMES[slug]} — PCS Changes")
        for comp_name in components:
            print(f"\n  {comp_name.upper()}:")
            print(f"    {'Judge':30s} {'Ctry':>4}  {'Team':>6} {'Indv':>6} {'Δ':>6}")
            print(f"    {'-' * 58}")

            shifts = []
            for jslug in shared:
                j = panels["olyt"][jslug]
                tv = skaters[(slug, "olyt")]["pcs_components"][jslug][comp_name]
                iv = skaters[(slug, "oly")]["pcs_components"][jslug][comp_name]
                d = iv - tv
                shifts.append(d)
                print(f"    {j['name']:30s} {j['country']:>4}  {tv:6.2f} {iv:6.2f} {d:+6.2f}")
            print(f"    {'AVERAGE':30s} {'':>4}  {'':>6} {'':>6} {mean(shifts):+6.2f}")

    # PCS total shift comparison
    subsection("PCS Total Shift: MCE vs FBG among repeat judges")
    print(f"  {'Judge':30s} {'Ctry':>4}  {'MCE PCS Δ':>9} {'FBG PCS Δ':>9} {'Diff':>7}")
    print(f"  {'-' * 68}")

    pcs_mce_shifts = {}
    pcs_fbg_shifts = {}
    for jslug in shared:
        j = panels["olyt"][jslug]
        mce_t = skaters[(MCE, "olyt")]["pcs_tally"][jslug]["score"]
        mce_i = skaters[(MCE, "oly")]["pcs_tally"][jslug]["score"]
        fbg_t = skaters[(FBG, "olyt")]["pcs_tally"][jslug]["score"]
        fbg_i = skaters[(FBG, "oly")]["pcs_tally"][jslug]["score"]
        mce_d = mce_i - mce_t
        fbg_d = fbg_i - fbg_t
        pcs_mce_shifts[jslug] = mce_d
        pcs_fbg_shifts[jslug] = fbg_d
        print(f"  {j['name']:30s} {j['country']:>4}  {mce_d:+9.2f} {fbg_d:+9.2f} {mce_d - fbg_d:+7.2f}")

    print(f"\n  {'AVERAGE':30s} {'':>4}  {mean(pcs_mce_shifts.values()):+9.2f} {mean(pcs_fbg_shifts.values()):+9.2f} "
          f"{mean(pcs_mce_shifts.values()) - mean(pcs_fbg_shifts.values()):+7.2f}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 5: PANEL SWAP IMPACT
    # ══════════════════════════════════════════════════════════════════════
    section("5. PANEL SWAP IMPACT")

    subsection("Judges who LEFT the panel (team only)")
    for jslug in only_team:
        j = panels["olyt"][jslug]
        mce_s = skaters[(MCE, "olyt")]["judge_scores"][jslug]["score"]
        fbg_s = skaters[(FBG, "olyt")]["judge_scores"][jslug]["score"]
        gap = mce_s - fbg_s
        print(f"  {j['name']:35s} ({j['country']})  MCE: {mce_s:.2f}  FBG: {fbg_s:.2f}  MCE-FBG: {gap:+.2f}")

    subsection("Judges who JOINED the panel (individual only)")
    for jslug in only_indv:
        j = panels["oly"][jslug]
        mce_s = skaters[(MCE, "oly")]["judge_scores"][jslug]["score"]
        fbg_s = skaters[(FBG, "oly")]["judge_scores"][jslug]["score"]
        gap = mce_s - fbg_s
        print(f"  {j['name']:35s} ({j['country']})  MCE: {mce_s:.2f}  FBG: {fbg_s:.2f}  MCE-FBG: {gap:+.2f}")

    # Net impact
    departed_mce_avg = mean([skaters[(MCE, "olyt")]["judge_scores"][j]["score"] for j in only_team])
    departed_fbg_avg = mean([skaters[(FBG, "olyt")]["judge_scores"][j]["score"] for j in only_team])
    departed_gap = departed_mce_avg - departed_fbg_avg

    joined_mce_avg = mean([skaters[(MCE, "oly")]["judge_scores"][j]["score"] for j in only_indv])
    joined_fbg_avg = mean([skaters[(FBG, "oly")]["judge_scores"][j]["score"] for j in only_indv])
    joined_gap = joined_mce_avg - joined_fbg_avg

    print(f"\n  Departed judges avg MCE-FBG gap: {departed_gap:+.2f}")
    print(f"  Joined judges avg MCE-FBG gap:   {joined_gap:+.2f}")
    print(f"  Panel swap effect on MCE-FBG:    {joined_gap - departed_gap:+.2f}")

    # Highlight Dabouis
    for jslug in only_indv:
        j = panels["oly"][jslug]
        if j["country"] == "FRA":
            mce_s = skaters[(MCE, "oly")]["judge_scores"][jslug]["score"]
            fbg_s = skaters[(FBG, "oly")]["judge_scores"][jslug]["score"]
            print(f"\n  KEY: {j['name']} (FRA) scored MCE {mce_s:.2f}, FBG {fbg_s:.2f}, gap {mce_s - fbg_s:+.2f}")
            # PCS detail
            mce_pcs = skaters[(MCE, "oly")]["pcs_tally"][jslug]["score"]
            fbg_pcs = skaters[(FBG, "oly")]["pcs_tally"][jslug]["score"]
            print(f"       PCS: MCE {mce_pcs:.2f}, FBG {fbg_pcs:.2f}, gap {mce_pcs - fbg_pcs:+.2f}")
            # Per-component
            for c in components:
                mv = skaters[(MCE, "oly")]["pcs_components"][jslug][c]
                fv = skaters[(FBG, "oly")]["pcs_components"][jslug][c]
                print(f"       {c}: MCE {mv:.2f}, FBG {fv:.2f}, gap {mv - fv:+.2f}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 6: CONTROL GROUP
    # ══════════════════════════════════════════════════════════════════════
    section("6. CONTROL GROUP — Other Teams at Both Events")

    all_teams = {MCE: NAMES[MCE], FBG: NAMES[FBG]}
    all_teams.update(CONTROL)
    all_short = {MCE: "MCE", FBG: "FBG"}
    all_short.update(CONTROL_SHORT)

    print(f"\n  {'Team':30s} {'Team RD':>8} {'Indv RD':>8} {'Δ':>7}")
    print(f"  {'-' * 58}")

    team_changes = {}
    for slug, name in all_teams.items():
        team_sk = get_skater(rds["olyt"], slug)
        indv_sk = get_skater(rds["oly"], slug)
        if team_sk and indv_sk:
            d = indv_sk["total_score"] - team_sk["total_score"]
            team_changes[slug] = d
            marker = " <<<" if slug in (MCE, FBG) else ""
            print(f"  {name:30s} {team_sk['total_score']:8.2f} {indv_sk['total_score']:8.2f} {d:+7.2f}{marker}")

    # Stats
    control_changes = [v for k, v in team_changes.items() if k not in (MCE, FBG)]
    if control_changes:
        avg_control = mean(control_changes)
        print(f"\n  Control group average Δ: {avg_control:+.2f}")
        print(f"  MCE Δ:                   {team_changes.get(MCE, 0):+.2f}  (vs control: {team_changes.get(MCE, 0) - avg_control:+.2f})")
        print(f"  FBG Δ:                   {team_changes.get(FBG, 0):+.2f}  (vs control: {team_changes.get(FBG, 0) - avg_control:+.2f})")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 7: STATISTICAL TEST
    # ══════════════════════════════════════════════════════════════════════
    section("7. STATISTICAL TEST — Paired Comparison of Repeat Judges")

    # For each repeat judge, compute: MCE shift - FBG shift (paired observation)
    paired_diffs = []
    for jslug in shared:
        mce_d = judge_mce_shifts[jslug]
        fbg_d = judge_fbg_shifts[jslug]
        paired_diffs.append(mce_d - fbg_d)

    n = len(paired_diffs)
    mean_diff = mean(paired_diffs)
    # Sample standard deviation
    if n > 1:
        ss = sum((x - mean_diff) ** 2 for x in paired_diffs) / (n - 1)
        sd = ss ** 0.5
        se = sd / (n ** 0.5)
        t_stat = mean_diff / se if se > 0 else float("inf")
    else:
        sd = 0
        se = 0
        t_stat = 0

    print(f"\n  Paired differences (MCE Δ - FBG Δ) for each repeat judge:")
    for jslug, d in zip(shared, paired_diffs):
        j = panels["olyt"][jslug]
        print(f"    {j['name']:30s} {d:+.2f}")

    print(f"\n  N = {n}")
    print(f"  Mean = {mean_diff:+.3f}")
    print(f"  SD   = {sd:.3f}")
    print(f"  SE   = {se:.3f}")
    print(f"  t    = {t_stat:.3f}  (df={n-1})")

    # Approximate p-value using t-distribution
    # For small n, use a lookup or scipy-free approximation
    # t-distribution with 6 df: critical values
    # t_0.05(6) = 1.943, t_0.025(6) = 2.447, t_0.01(6) = 3.143
    print(f"\n  Critical t-values (df={n-1}, one-tailed):")
    print(f"    p=0.10: t=1.440  |  p=0.05: t=1.943  |  p=0.025: t=2.447  |  p=0.01: t=3.143")

    abs_t = abs(t_stat)
    if abs_t >= 3.143:
        p_approx = "p < 0.01"
    elif abs_t >= 2.447:
        p_approx = "0.01 < p < 0.025"
    elif abs_t >= 1.943:
        p_approx = "0.025 < p < 0.05"
    elif abs_t >= 1.440:
        p_approx = "0.05 < p < 0.10"
    else:
        p_approx = "p > 0.10"

    direction = "MCE scored MORE harshly" if mean_diff < 0 else "FBG scored MORE harshly"
    print(f"\n  Result: t = {t_stat:.3f}, {p_approx} (one-tailed)")
    print(f"  Direction: {direction} at the individual event relative to team event")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 8: NARRATIVE SUMMARY
    # ══════════════════════════════════════════════════════════════════════
    section("8. NARRATIVE SUMMARY")

    mce_t = skaters[(MCE, "olyt")]["total_score"]
    mce_i = skaters[(MCE, "oly")]["total_score"]
    fbg_t = skaters[(FBG, "olyt")]["total_score"]
    fbg_i = skaters[(FBG, "oly")]["total_score"]

    print(f"""
  THE QUESTION:
  MCE's RD dropped {abs(mce_i - mce_t):.2f} from team ({mce_t:.2f}) to individual ({mce_i:.2f}).
  FBG's RD rose {fbg_i - fbg_t:.2f} from team ({fbg_t:.2f}) to individual ({fbg_i:.2f}).
  Both danced the same program 3 days apart at the same venue.
  7 of 9 judges served on both panels.

  KEY FINDINGS:

  1. REPEAT JUDGES: Among the 7 shared judges, the average scoring shift was:
     MCE: {avg_mce_shift:+.2f} per judge  |  FBG: {avg_fbg_shift:+.2f} per judge
     Differential: {avg_diff_shift:+.2f} (negative = judges moved against MCE relative to FBG)

  2. STATISTICAL TEST: The paired t-test yields t = {t_stat:.3f} ({p_approx}).
     {"This is statistically significant — the asymmetric treatment is unlikely due to chance." if abs_t >= 1.943 else "This does not reach conventional statistical significance, though the sample is small (n=7)."}

  3. PANEL SWAP: The 2 judges who left vs 2 who joined shifted the MCE-FBG gap by {joined_gap - departed_gap:+.2f}.
     {"The panel change favored FBG." if joined_gap < departed_gap else "The panel change favored MCE."}

  4. CONTROL GROUP: The average team→individual change for other teams was {avg_control:+.2f}.
     MCE's {team_changes.get(MCE, 0):+.2f} is {abs(team_changes.get(MCE, 0) - avg_control):.2f} worse than average.
     FBG's {team_changes.get(FBG, 0):+.2f} is {abs(team_changes.get(FBG, 0) - avg_control):.2f} {"better" if team_changes.get(FBG, 0) > avg_control else "worse"} than average.

  5. PCS vs GOE: Among repeat judges, the PCS shift differential (MCE-FBG) was
     {mean(pcs_mce_shifts.values()) - mean(pcs_fbg_shifts.values()):+.2f}, suggesting PCS {"was" if abs(mean(pcs_mce_shifts.values()) - mean(pcs_fbg_shifts.values())) > 0.2 else "was not"} a major factor.
""")

    # ══════════════════════════════════════════════════════════════════════
    # VISUALIZATION
    # ══════════════════════════════════════════════════════════════════════
    section("9. GENERATING VISUALIZATION")

    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle("RD Team→Individual Scoring Asymmetry: MCE vs FBG\n"
                 "2026 Olympics — Same dance, 3 days apart, 7 of 9 judges shared",
                 fontsize=14, fontweight="bold", y=0.98)

    # ── Plot 1: Paired dot plot — MCE-FBG gap per repeat judge ──
    ax = axes[0, 0]
    judge_names_short = []
    team_gaps = []
    indv_gaps = []
    for jslug in shared:
        j = panels["olyt"][jslug]
        name_parts = j["name"].split()
        short_name = f"{name_parts[-1]} ({j['country']})"
        judge_names_short.append(short_name)
        tg = skaters[(MCE, "olyt")]["judge_scores"][jslug]["score"] - skaters[(FBG, "olyt")]["judge_scores"][jslug]["score"]
        ig = skaters[(MCE, "oly")]["judge_scores"][jslug]["score"] - skaters[(FBG, "oly")]["judge_scores"][jslug]["score"]
        team_gaps.append(tg)
        indv_gaps.append(ig)

    y_pos = np.arange(len(shared))
    ax.scatter(team_gaps, y_pos, color="#2196F3", s=80, zorder=3, label="Team Event")
    ax.scatter(indv_gaps, y_pos, color="#F44336", s=80, zorder=3, label="Individual")
    for i in range(len(shared)):
        ax.annotate("", xy=(indv_gaps[i], y_pos[i]), xytext=(team_gaps[i], y_pos[i]),
                     arrowprops=dict(arrowstyle="->", color="#666", lw=1.5))
    ax.axvline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(judge_names_short, fontsize=9)
    ax.set_xlabel("MCE − FBG Score (positive = MCE ahead)", fontsize=10)
    ax.set_title("Per-Judge MCE-FBG Gap: Team → Individual", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9, loc="lower right")
    ax.invert_yaxis()

    # ── Plot 2: Bar chart — team→individual change by team ──
    ax = axes[0, 1]
    sorted_teams = sorted(team_changes.items(), key=lambda x: x[1])
    team_names_plot = []
    team_vals_plot = []
    team_colors_plot = []
    for slug, d in sorted_teams:
        short = all_short.get(slug, slug[:3].upper())
        team_names_plot.append(short)
        team_vals_plot.append(d)
        if slug == MCE:
            team_colors_plot.append("#B22234")
        elif slug == FBG:
            team_colors_plot.append("#0055A4")
        else:
            team_colors_plot.append("#888888")

    bars = ax.barh(team_names_plot, team_vals_plot, color=team_colors_plot,
                   edgecolor="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.8)
    if control_changes:
        ax.axvline(avg_control, color="#888", linewidth=1, linestyle="--", alpha=0.7,
                   label=f"Control avg: {avg_control:+.2f}")
    for bar, val in zip(bars, team_vals_plot):
        x = val + (0.05 if val >= 0 else -0.05)
        ha = "left" if val >= 0 else "right"
        ax.text(x, bar.get_y() + bar.get_height() / 2, f"{val:+.2f}",
                ha=ha, va="center", fontsize=9)
    ax.set_xlabel("Team → Individual RD Score Change", fontsize=10)
    ax.set_title("Team→Individual Change by Team\n(MCE red, FBG blue, others gray)", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)
    ax.invert_yaxis()

    # ── Plot 3: Paired comparison — MCE shift vs FBG shift per judge ──
    ax = axes[1, 0]
    mce_shift_vals = [judge_mce_shifts[j] for j in shared]
    fbg_shift_vals = [judge_fbg_shifts[j] for j in shared]

    x_pos = np.arange(len(shared))
    width = 0.35
    ax.bar(x_pos - width / 2, mce_shift_vals, width, label="MCE Δ", color="#B22234",
           edgecolor="black", linewidth=0.5)
    ax.bar(x_pos + width / 2, fbg_shift_vals, width, label="FBG Δ", color="#0055A4",
           edgecolor="black", linewidth=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(judge_names_short, fontsize=8, rotation=45, ha="right")
    ax.set_ylabel("Score Change (Indv − Team)", fontsize=10)
    ax.set_title("Per-Judge Score Shift: Team→Individual\n(MCE red vs FBG blue)", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)

    # ── Plot 4: Differential shift (MCE Δ - FBG Δ) per judge ──
    ax = axes[1, 1]
    diff_vals = [judge_diff_shifts[j] for j in shared]
    colors_diff = ["#B22234" if d < 0 else "#0055A4" for d in diff_vals]

    bars = ax.bar(x_pos, diff_vals, color=colors_diff, edgecolor="black", linewidth=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axhline(mean_diff, color="#9C27B0", linewidth=1.5, linestyle="--",
               label=f"Mean: {mean_diff:+.2f}")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(judge_names_short, fontsize=8, rotation=45, ha="right")
    ax.set_ylabel("MCE Δ − FBG Δ (negative = against MCE)", fontsize=10)
    ax.set_title("Differential Shift per Judge\n(red = moved against MCE, blue = moved for MCE)",
                 fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)

    for bar, val in zip(bars, diff_vals):
        y = val + (0.05 if val >= 0 else -0.15)
        ax.text(bar.get_x() + bar.get_width() / 2, y, f"{val:+.2f}",
                ha="center", va="bottom" if val >= 0 else "top", fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plot_path = PLOT_DIR / "rd_team_vs_individual.png"
    plt.savefig(plot_path, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"\n  Saved: {plot_path}")


if __name__ == "__main__":
    main()
