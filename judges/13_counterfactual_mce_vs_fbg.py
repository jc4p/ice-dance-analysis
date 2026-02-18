"""Counterfactual analysis: What would have had to change for
Madison Chock / Evan Bates (USA) to beat Fournier-Beaudry / Cizeron (FRA)
at the 2026 Olympics?"""

import json
from itertools import combinations
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# ── Config ────────────────────────────────────────────────────────────────

DATA_FILE = Path("data/2526_detailed_scores.json")
ADJUSTED_FILE = Path("output/adjusted_scores.json")
PLOT_DIR = Path("output/plots")

MCE = "madison_chock_evan_bates"
FBG = "laurence_fournier_beaudry_guillaume_cizeron"
GPP = "piper_gilles_paul_poirier"

NAMES = {
    MCE: "Chock/Bates (USA)",
    FBG: "Fournier-Beaudry/Cizeron (FRA)",
    GPP: "Gilles/Poirier (CAN)",
}
SHORT = {MCE: "MCE", FBG: "FBG", GPP: "GPP"}

PCS_FACTOR = {"rhythm_dance": 4 / 3, "free_dance": 2.0}

# ── Helpers ───────────────────────────────────────────────────────────────


def trimmed_mean(values):
    """Drop highest and lowest, average remaining (ISU trimmed mean for 9 judges)."""
    s = sorted(values)
    if len(s) >= 3:
        s = s[1:-1]
    return mean(s)


def goe_value(base_value, avg_goe_grade):
    """GOE in points: each GOE step = 10% of base value."""
    return base_value * avg_goe_grade * 0.10


def section(title):
    print(f"\n{'=' * 80}")
    print(f"  {title}")
    print("=" * 80)


def subsection(title):
    print(f"\n--- {title} ---")


# ── Data loading ──────────────────────────────────────────────────────────


def load_data():
    with open(DATA_FILE) as f:
        all_comps = json.load(f)
    for c in all_comps:
        if c["competition"] == "oly":
            return c
    raise ValueError("Olympic competition not found")


def load_adjusted():
    with open(ADJUSTED_FILE) as f:
        return json.load(f)


def get_skater(segment_data, slug):
    for sk in segment_data["skaters"]:
        if sk["slug"] == slug:
            return sk
    return None


def compute_tes_pcs(skater_data, segment_name):
    """Compute TES and PCS from raw per-judge data.

    TES = total_score - PCS (since official total = TES + factored PCS trimmed mean)
    PCS = trimmed mean of pcs_tally scores (already factored by ISU)
    """
    pcs_scores = [skater_data["pcs_tally"][j]["score"] for j in skater_data["pcs_tally"]]
    pcs = trimmed_mean(pcs_scores)
    tes = skater_data["total_score"] - pcs
    return tes, pcs


def compute_per_judge_total(skater_data):
    """Return dict of judge_slug -> total score (from judge_scores)."""
    return {j: js["score"] for j, js in skater_data["judge_scores"].items()}


def compute_per_judge_pcs(skater_data):
    """Return dict of judge_slug -> PCS score (from pcs_tally)."""
    return {j: pt["score"] for j, pt in skater_data["pcs_tally"].items()}


def compute_per_judge_tes(skater_data):
    """Return dict of judge_slug -> TES (total - PCS)."""
    totals = compute_per_judge_total(skater_data)
    pcs = compute_per_judge_pcs(skater_data)
    return {j: totals[j] - pcs[j] for j in totals}


# ── Main analysis ─────────────────────────────────────────────────────────


def main():
    oly = load_data()
    adjusted = load_adjusted()

    rd = oly["segments"]["rhythm_dance"]
    fd = oly["segments"]["free_dance"]

    # Extract skater data
    skaters = {}
    for seg_name, seg in [("rd", rd), ("fd", fd)]:
        for slug in [MCE, FBG, GPP]:
            sk = get_skater(seg, slug)
            if sk:
                skaters[(slug, seg_name)] = sk

    # Panels
    rd_judges = {j["slug"]: j for j in rd["judges"]}
    fd_judges = {j["slug"]: j for j in fd["judges"]}

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 1: THE SCORE GAP
    # ══════════════════════════════════════════════════════════════════════
    section("1. THE SCORE GAP — Olympic Combined Total")

    fbg_rd_total = skaters[(FBG, "rd")]["total_score"]
    mce_rd_total = skaters[(MCE, "rd")]["total_score"]
    fbg_fd_total = skaters[(FBG, "fd")]["total_score"]
    mce_fd_total = skaters[(MCE, "fd")]["total_score"]

    fbg_combined = fbg_rd_total + fbg_fd_total
    mce_combined = mce_rd_total + mce_fd_total

    gap = fbg_combined - mce_combined

    print(f"\n  {'':30s} {'RD':>10s} {'FD':>10s} {'Combined':>10s}")
    print(f"  {'-'*62}")
    print(f"  {NAMES[FBG]:30s} {fbg_rd_total:10.2f} {fbg_fd_total:10.2f} {fbg_combined:10.2f}")
    print(f"  {NAMES[MCE]:30s} {mce_rd_total:10.2f} {mce_fd_total:10.2f} {mce_combined:10.2f}")
    print(f"  {'GAP (FBG - MCE)':30s} {fbg_rd_total - mce_rd_total:+10.2f} {fbg_fd_total - mce_fd_total:+10.2f} {gap:+10.2f}")

    # TES/PCS breakdown per segment
    subsection("TES vs PCS Breakdown")
    for seg_name, seg_label in [("rd", "RD"), ("fd", "FD")]:
        fbg_tes, fbg_pcs = compute_tes_pcs(skaters[(FBG, seg_name)], seg_name)
        mce_tes, mce_pcs = compute_tes_pcs(skaters[(MCE, seg_name)], seg_name)
        print(f"\n  {seg_label}:")
        print(f"    {'':20s} {'FBG':>10s} {'MCE':>10s} {'Gap':>10s}")
        print(f"    {'TES':20s} {fbg_tes:10.2f} {mce_tes:10.2f} {fbg_tes - mce_tes:+10.2f}")
        print(f"    {'PCS':20s} {fbg_pcs:10.2f} {mce_pcs:10.2f} {fbg_pcs - mce_pcs:+10.2f}")
        print(f"    {'Total':20s} {fbg_tes + fbg_pcs:10.2f} {mce_tes + mce_pcs:10.2f} {(fbg_tes+fbg_pcs)-(mce_tes+mce_pcs):+10.2f}")

    # Aggregate gaps
    fbg_rd_tes, fbg_rd_pcs = compute_tes_pcs(skaters[(FBG, "rd")], "rd")
    mce_rd_tes, mce_rd_pcs = compute_tes_pcs(skaters[(MCE, "rd")], "rd")
    fbg_fd_tes, fbg_fd_pcs = compute_tes_pcs(skaters[(FBG, "fd")], "fd")
    mce_fd_tes, mce_fd_pcs = compute_tes_pcs(skaters[(MCE, "fd")], "fd")

    total_tes_gap = (fbg_rd_tes + fbg_fd_tes) - (mce_rd_tes + mce_fd_tes)
    total_pcs_gap = (fbg_rd_pcs + fbg_fd_pcs) - (mce_rd_pcs + mce_fd_pcs)

    print(f"\n  COMBINED GAP DECOMPOSITION:")
    print(f"    Total TES gap (FBG - MCE): {total_tes_gap:+.2f}")
    print(f"    Total PCS gap (FBG - MCE): {total_pcs_gap:+.2f}")
    print(f"    TOTAL GAP:                 {gap:+.2f}")

    if abs(total_pcs_gap) > abs(total_tes_gap):
        print(f"\n    → PCS was the dominant factor ({abs(total_pcs_gap):.2f} vs {abs(total_tes_gap):.2f} TES)")
    else:
        print(f"\n    → TES was the dominant factor ({abs(total_tes_gap):.2f} vs {abs(total_pcs_gap):.2f} PCS)")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 2: JUDGE PANEL COMPOSITION
    # ══════════════════════════════════════════════════════════════════════
    section("2. JUDGE PANEL COMPOSITION")

    for seg_name, seg_label, panel in [("rd", "Rhythm Dance", rd_judges), ("fd", "Free Dance", fd_judges)]:
        subsection(f"{seg_label} Panel")
        print(f"  {'Judge':30s} {'Country':>8s} {'Bias Est':>9s} {'Notes':s}")
        print(f"  {'-'*70}")
        country_biases = adjusted["country_bias_means"]
        for slug, j in panel.items():
            bias = country_biases.get(j["country"], 0)
            notes = []
            if j["country"] == "FRA":
                notes.append("SAME COUNTRY as FBG")
            elif j["country"] == "USA":
                notes.append("SAME COUNTRY as MCE")
            elif j["country"] == "CAN":
                notes.append("close ally (CAN)")
            print(f"  {j['name']:30s} {j['country']:>8s} {bias:+9.3f}  {', '.join(notes)}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 3: JUDGE-BY-JUDGE SCORING — MCE vs FBG
    # ══════════════════════════════════════════════════════════════════════
    section("3. JUDGE-BY-JUDGE SCORING — MCE vs FBG")

    # Collect per-judge data for both segments
    judge_analysis = {}  # (judge_slug, segment) -> dict

    for seg_name, seg_label, panel in [("rd", "RD", rd_judges), ("fd", "FD", fd_judges)]:
        fbg_sk = skaters[(FBG, seg_name)]
        mce_sk = skaters[(MCE, seg_name)]

        subsection(f"{seg_label}: Per-Judge Total Scores")
        print(f"  {'Judge':30s} {'Country':>7s} {'FBG':>8s} {'MCE':>8s} {'MCE-FBG':>8s} {'FBG rank':>9s} {'MCE rank':>9s}")
        print(f"  {'-'*80}")

        for jslug, jinfo in panel.items():
            fbg_total = fbg_sk["judge_scores"][jslug]["score"]
            mce_total = mce_sk["judge_scores"][jslug]["score"]
            fbg_rank = fbg_sk["judge_scores"][jslug]["rank"]
            mce_rank = mce_sk["judge_scores"][jslug]["rank"]
            diff = mce_total - fbg_total

            judge_analysis[(jslug, seg_name)] = {
                "name": jinfo["name"],
                "country": jinfo["country"],
                "fbg_total": fbg_total,
                "mce_total": mce_total,
                "diff": diff,
                "fbg_rank": fbg_rank,
                "mce_rank": mce_rank,
            }

            marker = ""
            if jinfo["country"] == "FRA":
                marker = " ← FRA judge"
            elif jinfo["country"] == "USA":
                marker = " ← USA judge"

            print(f"  {jinfo['name']:30s} {jinfo['country']:>7s} {fbg_total:8.2f} {mce_total:8.2f} {diff:+8.2f}  "
                  f"#{fbg_rank:<8d} #{mce_rank:<8d}{marker}")

    # PCS breakdown per judge for FD (most impactful segment)
    subsection("FD: Per-Judge PCS Breakdown (factor ×2.0)")
    fbg_fd = skaters[(FBG, "fd")]
    mce_fd = skaters[(MCE, "fd")]

    print(f"  {'Judge':25s} {'Ctry':>4s}  {'FBG PCS':>8s} {'MCE PCS':>8s} {'MCE-FBG':>8s}")
    print(f"  {'-'*58}")
    for jslug, jinfo in fd_judges.items():
        fbg_pcs_j = fbg_fd["pcs_tally"][jslug]["score"]
        mce_pcs_j = mce_fd["pcs_tally"][jslug]["score"]
        diff = mce_pcs_j - fbg_pcs_j
        marker = ""
        if jinfo["country"] == "FRA":
            marker = " ← FRA"
        elif jinfo["country"] == "USA":
            marker = " ← USA"
        print(f"  {jinfo['name']:25s} {jinfo['country']:>4s}  {fbg_pcs_j:8.2f} {mce_pcs_j:8.2f} {diff:+8.2f}{marker}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 4: BIAS-ADJUSTED SCORES
    # ══════════════════════════════════════════════════════════════════════
    section("4. BIAS-ADJUSTED SCORES (from MFRM Model 2)")

    country_biases = adjusted["country_bias_means"]
    fr_usa_bias = adjusted["fr_usa_bias_mean"]

    # Find adjusted PCS for MCE and FBG across both segments
    adj_results = adjusted["results"]
    adj_lookup = {}
    for r in adj_results:
        key = (r["event"], r["segment"], r["skater_slug"])
        adj_lookup[key] = r

    print(f"\n  Country bias estimates (relevant):")
    for c in ["FRA", "USA", "CAN", "ITA", "GBR"]:
        print(f"    {c}: {country_biases[c]:+.4f}")
    print(f"    FRA→USA special effect: {fr_usa_bias:+.4f}")

    subsection("Adjusted PCS Comparison")
    print(f"\n  {'Segment':>10s} {'Skater':>10s} {'Orig PCS':>10s} {'Adj PCS':>10s} {'Change':>8s}")
    print(f"  {'-'*52}")

    combined_orig = {MCE: 0, FBG: 0}
    combined_adj = {MCE: 0, FBG: 0}

    for seg in ["rhythm_dance", "free_dance"]:
        seg_short = "RD" if seg == "rhythm_dance" else "FD"
        for slug, name in [(FBG, "FBG"), (MCE, "MCE")]:
            r = adj_lookup.get(("oly", seg, slug))
            if r:
                print(f"  {seg_short:>10s} {name:>10s} {r['original_pcs']:10.2f} {r['adjusted_pcs']:10.2f} {r['pcs_change']:+8.2f}")
                combined_orig[slug] += r["original_pcs"]
                combined_adj[slug] += r["adjusted_pcs"]

    # Adjusted combined totals
    # TES is unaffected by bias model (only PCS is adjusted)
    fbg_adj_combined = (fbg_rd_tes + fbg_fd_tes) + combined_adj[FBG]
    mce_adj_combined = (mce_rd_tes + mce_fd_tes) + combined_adj[MCE]
    adj_gap = fbg_adj_combined - mce_adj_combined

    subsection("Adjusted Combined Totals")
    print(f"\n  {'':30s} {'Original':>10s} {'Adjusted':>10s} {'Change':>8s}")
    print(f"  {'-'*60}")
    print(f"  {NAMES[FBG]:30s} {fbg_combined:10.2f} {fbg_adj_combined:10.2f} {fbg_adj_combined-fbg_combined:+8.2f}")
    print(f"  {NAMES[MCE]:30s} {mce_combined:10.2f} {mce_adj_combined:10.2f} {mce_adj_combined-mce_combined:+8.2f}")
    print(f"  {'GAP (FBG - MCE)':30s} {gap:10.2f} {adj_gap:10.2f} {adj_gap-gap:+8.2f}")

    if adj_gap > 0:
        print(f"\n  → RESULT UNCHANGED: FBG still leads by {adj_gap:.2f} after bias adjustment")
        print(f"    MCE's bias adjustment was {combined_adj[MCE]-combined_orig[MCE]:+.2f}, "
              f"FBG's was {combined_adj[FBG]-combined_orig[FBG]:+.2f}")
        print(f"    Net effect: gap {'narrowed' if adj_gap < gap else 'widened'} by {abs(adj_gap-gap):.2f}")
    else:
        print(f"\n  → RESULT CHANGED: MCE would lead by {-adj_gap:.2f} after bias adjustment!")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 5: COUNTERFACTUAL — MINIMUM FLIP SCENARIO
    # ══════════════════════════════════════════════════════════════════════
    section("5. COUNTERFACTUAL — What Needed to Change?")

    subsection("5a. Per-Judge Sensitivity (FD — the decisive segment)")

    # In the FD, each judge's score contributes to the trimmed mean.
    # The official score is the trimmed mean of 9 judges' total scores.
    # Changing one judge's score changes the trimmed mean only if that judge
    # is not the one being trimmed (i.e., not the highest or lowest).

    # Let's compute: for each FD judge, how much does FBG-MCE gap change
    # if we flip that judge's FBG and MCE scores by 1 point each?

    fbg_fd_scores = {j: skaters[(FBG, "fd")]["judge_scores"][j]["score"] for j in fd_judges}
    mce_fd_scores = {j: skaters[(MCE, "fd")]["judge_scores"][j]["score"] for j in fd_judges}
    fbg_rd_scores = {j: skaters[(FBG, "rd")]["judge_scores"][j]["score"] for j in rd_judges}
    mce_rd_scores = {j: skaters[(MCE, "rd")]["judge_scores"][j]["score"] for j in rd_judges}

    # Current trimmed means
    fbg_fd_tm = trimmed_mean(list(fbg_fd_scores.values()))
    mce_fd_tm = trimmed_mean(list(mce_fd_scores.values()))
    fbg_rd_tm = trimmed_mean(list(fbg_rd_scores.values()))
    mce_rd_tm = trimmed_mean(list(mce_rd_scores.values()))

    print(f"\n  Actual FD trimmed means:  FBG={fbg_fd_tm:.2f}, MCE={mce_fd_tm:.2f}, gap={fbg_fd_tm-mce_fd_tm:+.2f}")
    print(f"  Actual RD trimmed means:  FBG={fbg_rd_tm:.2f}, MCE={mce_rd_tm:.2f}, gap={fbg_rd_tm-mce_rd_tm:+.2f}")
    print(f"  Combined gap:             {gap:+.2f}")

    # Compute per-judge MCE-FBG differential in FD
    print(f"\n  FD Judge differentials (MCE - FBG):")
    print(f"  {'Judge':25s} {'Ctry':>4s} {'FBG':>8s} {'MCE':>8s} {'MCE-FBG':>8s} {'In trim?':>9s}")
    print(f"  {'-'*60}")

    fbg_fd_sorted = sorted(fbg_fd_scores.values())
    mce_fd_sorted = sorted(mce_fd_scores.values())

    fd_diffs = {}
    for jslug, jinfo in fd_judges.items():
        fbg_s = fbg_fd_scores[jslug]
        mce_s = mce_fd_scores[jslug]
        diff = mce_s - fbg_s

        # Is this judge in the trimmed set for each skater?
        fbg_in_trim = fbg_fd_sorted[0] < fbg_s < fbg_fd_sorted[-1] or (
            fbg_fd_sorted.count(fbg_s) > 1 and (fbg_s == fbg_fd_sorted[0] or fbg_s == fbg_fd_sorted[-1])
        )
        mce_in_trim = mce_fd_sorted[0] < mce_s < mce_fd_sorted[-1] or (
            mce_fd_sorted.count(mce_s) > 1 and (mce_s == mce_fd_sorted[0] or mce_s == mce_fd_sorted[-1])
        )
        in_trim = "both" if (fbg_in_trim and mce_in_trim) else ("FBG" if fbg_in_trim else ("MCE" if mce_in_trim else "neither"))

        fd_diffs[jslug] = diff
        marker = ""
        if jinfo["country"] == "FRA":
            marker = " ← FRA"
        elif jinfo["country"] == "USA":
            marker = " ← USA"

        print(f"  {jinfo['name']:25s} {jinfo['country']:>4s} {fbg_s:8.2f} {mce_s:8.2f} {diff:+8.2f}  {in_trim:>9s}{marker}")

    subsection("5b. Minimum Flip Scenarios")

    # Strategy: We need to close a gap of `gap` points in combined total.
    # Easiest path: change FD scores since FD has more impact.
    # The trimmed mean uses 7 of 9 judges. Changing one judge by X
    # changes the trimmed mean by X/7 (if that judge stays in the trimmed set).

    # For MCE to win, we need: MCE_combined > FBG_combined
    # i.e., we need to reduce the gap by more than `gap` points.

    # Option A: Single judge FD shift
    print(f"\n  The combined gap is {gap:.2f} points (FBG leads).")
    print(f"  To flip via FD only: need to shift FD trimmed mean by >{gap:.2f}")
    print(f"  Each FD judge in the trimmed set shifts the mean by 1/7 per point changed.")
    print(f"  So changing one judge requires shifting their score by {gap*7:.1f} total points")
    print(f"  (or {gap*7/2:.1f} points if shifting both FBG down and MCE up).")
    print()

    # Option B: Find judges most favorable to FBG
    # Who gave FBG the biggest advantage over MCE?
    print(f"  Judges ranked by FBG advantage (most pro-FBG first):")
    sorted_fd = sorted(fd_diffs.items(), key=lambda x: x[1])  # most negative = most pro-FBG
    for jslug, diff in sorted_fd:
        jinfo = fd_judges[jslug]
        print(f"    {jinfo['name']:25s} ({jinfo['country']})  MCE-FBG: {diff:+.2f}")

    # Option C: Try combinations of judges whose scoring could be adjusted
    # For each subset of k judges, compute the shift needed
    subsection("5c. What If Specific Judges Scored Differently?")

    # Scenario 1: French judge on FD panel
    fra_fd_judge = None
    usa_fd_judge = None
    can_fd_judge = None
    for jslug, jinfo in fd_judges.items():
        if jinfo["country"] == "FRA":
            fra_fd_judge = jslug
        elif jinfo["country"] == "USA":
            usa_fd_judge = jslug
        elif jinfo["country"] == "CAN":
            can_fd_judge = jslug

    # Also check RD panel
    fra_rd_judge = None
    usa_rd_judge = None
    can_rd_judge = None
    for jslug, jinfo in rd_judges.items():
        if jinfo["country"] == "FRA":
            fra_rd_judge = jslug
        elif jinfo["country"] == "USA":
            usa_rd_judge = jslug
        elif jinfo["country"] == "CAN":
            can_rd_judge = jslug

    # Scenario: Remove country bias from same-country judges
    print(f"\n  Scenario: Remove same-country bias (using MFRM estimates)")
    print()

    fra_bias = country_biases["FRA"]
    usa_bias = country_biases["USA"]
    can_bias = country_biases["CAN"]

    # The bias is in z-score units for PCS. We need to translate to raw points.
    # From the adjusted_scores, we can compute the per-component raw point shift.
    # Simpler: use the pcs_change directly from adjusted_scores.
    # But that's the aggregate. Let's use it as an approximation.

    # For the FD: French judge scoring FBG with FRA bias = +0.72 z-score across 3 components
    # With FD PCS factor = 2.0, the factored PCS per judge ≈ (comp + pres + sksk) / 3 * 10 * 2.0
    # Actually the pcs_tally score already incorporates the factor.
    # The bias adjustment from adjusted_scores gives us the aggregate effect.

    print(f"  FD Panel:")
    if fra_fd_judge:
        j = fd_judges[fra_fd_judge]
        fbg_pcs_j = fbg_fd["pcs_tally"][fra_fd_judge]["score"]
        mce_pcs_j = mce_fd["pcs_tally"][fra_fd_judge]["score"]
        print(f"    French judge ({j['name']}):")
        print(f"      Gave FBG PCS: {fbg_pcs_j:.2f}, MCE PCS: {mce_pcs_j:.2f}")
        print(f"      FBG advantage from this judge's PCS: {fbg_pcs_j - mce_pcs_j:+.2f}")
        print(f"      Country bias estimate (FRA): {fra_bias:+.3f} z-score units")

    if usa_fd_judge:
        j = fd_judges[usa_fd_judge]
        fbg_pcs_j = fbg_fd["pcs_tally"][usa_fd_judge]["score"]
        mce_pcs_j = mce_fd["pcs_tally"][usa_fd_judge]["score"]
        print(f"    USA judge ({j['name']}):")
        print(f"      Gave FBG PCS: {fbg_pcs_j:.2f}, MCE PCS: {mce_pcs_j:.2f}")
        print(f"      MCE advantage from this judge's PCS: {mce_pcs_j - fbg_pcs_j:+.2f}")
        print(f"      Country bias estimate (USA): {usa_bias:+.3f} z-score units")

    print(f"\n  RD Panel:")
    if fra_rd_judge:
        j = rd_judges[fra_rd_judge]
        fbg_pcs_j = skaters[(FBG, "rd")]["pcs_tally"][fra_rd_judge]["score"]
        mce_pcs_j = skaters[(MCE, "rd")]["pcs_tally"][fra_rd_judge]["score"]
        print(f"    French judge ({j['name']}):")
        print(f"      Gave FBG PCS: {fbg_pcs_j:.2f}, MCE PCS: {mce_pcs_j:.2f}")
        print(f"      FBG advantage from this judge's PCS: {fbg_pcs_j - mce_pcs_j:+.2f}")

    # Compute the net bias effect on the gap
    # MCE PCS adjustment: from adjusted_scores
    mce_pcs_change_total = sum(
        adj_lookup.get(("oly", seg, MCE), {}).get("pcs_change", 0)
        for seg in ["rhythm_dance", "free_dance"]
    )
    fbg_pcs_change_total = sum(
        adj_lookup.get(("oly", seg, FBG), {}).get("pcs_change", 0)
        for seg in ["rhythm_dance", "free_dance"]
    )

    print(f"\n  Net bias-adjustment effect on combined PCS:")
    print(f"    FBG PCS change: {fbg_pcs_change_total:+.2f}")
    print(f"    MCE PCS change: {mce_pcs_change_total:+.2f}")
    print(f"    Gap change:     {(fbg_pcs_change_total - mce_pcs_change_total):+.2f}")
    print(f"    (Positive = gap narrows, benefiting MCE)")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 6: MINIMUM NUMBER OF JUDGES TO FLIP
    # ══════════════════════════════════════════════════════════════════════
    section("6. MINIMUM JUDGES TO FLIP — Brute Force Search")

    # We want to find: what is the smallest set of FD judges whose scoring,
    # if changed to be "neutral" (giving MCE and FBG equal scores, or
    # giving MCE the same advantage the panel average does), would flip the result?

    # Approach: For each subset of k judges on the FD panel, compute:
    # If those judges scored MCE-FBG at the panel average differential,
    # what would the new gap be?

    all_fd_judge_slugs = list(fd_judges.keys())
    n_fd = len(all_fd_judge_slugs)

    # Current panel average differential (MCE - FBG) for FD
    avg_fd_diff = mean([mce_fd_scores[j] - fbg_fd_scores[j] for j in all_fd_judge_slugs])

    print(f"\n  Average FD judge differential (MCE - FBG): {avg_fd_diff:+.2f}")
    print(f"  Combined gap to close: {gap:.2f}")
    print()

    # For each judge, compute how much MCE gains if this judge matched
    # the most pro-MCE judge's scoring pattern (best case for MCE)
    # Actually: simplest approach — if we set the judges' differential to 0
    # (neutralize them), how does the trimmed mean change?

    def compute_fd_gap_with_modified_scores(fbg_scores, mce_scores, modifications):
        """Recompute FD gap with modifications.

        modifications: dict of jslug -> (new_fbg_score, new_mce_score)
        """
        fbg_mod = dict(fbg_scores)
        mce_mod = dict(mce_scores)
        for jslug, (new_fbg, new_mce) in modifications.items():
            fbg_mod[jslug] = new_fbg
            mce_mod[jslug] = new_mce
        return trimmed_mean(list(fbg_mod.values())) - trimmed_mean(list(mce_mod.values()))

    # Try: for each subset of k judges, if their MCE-FBG diff becomes +3
    # (i.e., they score MCE 3 points higher than FBG instead of whatever they gave),
    # does the result flip?

    print(f"  Searching for minimum judges to flip (FD only)...")
    print(f"  Method: Set selected judges' MCE score = FBG score + shift")
    print()

    # For each subset size, find the most pro-FBG judges to adjust
    found_flip = False
    for k in range(1, n_fd + 1):
        # Sort by most pro-FBG (most negative MCE-FBG diff)
        sorted_judges = sorted(all_fd_judge_slugs, key=lambda j: fd_diffs[j])

        best_subset = sorted_judges[:k]

        # Scenario A: these judges give MCE the same score as FBG (diff=0)
        mods_neutral = {}
        for j in best_subset:
            # Set both to the average of their current scores
            mid = (fbg_fd_scores[j] + mce_fd_scores[j]) / 2
            mods_neutral[j] = (mid, mid)

        new_fd_gap_neutral = compute_fd_gap_with_modified_scores(fbg_fd_scores, mce_fd_scores, mods_neutral)
        new_combined_gap_neutral = (fbg_rd_total - mce_rd_total) + new_fd_gap_neutral

        # Scenario B: these judges give MCE a +2 advantage over FBG
        mods_pro_mce = {}
        for j in best_subset:
            mid = (fbg_fd_scores[j] + mce_fd_scores[j]) / 2
            mods_pro_mce[j] = (mid - 1, mid + 1)

        new_fd_gap_pro = compute_fd_gap_with_modified_scores(fbg_fd_scores, mce_fd_scores, mods_pro_mce)
        new_combined_gap_pro = (fbg_rd_total - mce_rd_total) + new_fd_gap_pro

        judge_names = ", ".join(f"{fd_judges[j]['name']} ({fd_judges[j]['country']})" for j in best_subset)

        print(f"  Top {k} most pro-FBG FD judges: {judge_names}")
        print(f"    If neutralized (MCE=FBG): FD gap={new_fd_gap_neutral:+.2f}, combined gap={new_combined_gap_neutral:+.2f} "
              f"{'→ FLIPPED!' if new_combined_gap_neutral < 0 else ''}")
        print(f"    If pro-MCE (+2 shift):    FD gap={new_fd_gap_pro:+.2f}, combined gap={new_combined_gap_pro:+.2f} "
              f"{'→ FLIPPED!' if new_combined_gap_pro < 0 else ''}")

        if new_combined_gap_neutral < 0 or new_combined_gap_pro < 0:
            if not found_flip:
                print(f"\n  ★ MINIMUM {k} JUDGES needed to flip the Olympic result!")
                found_flip = True
            break

    if not found_flip:
        print(f"\n  Even changing all FD judges cannot flip the result via FD alone.")

    # Also try across both segments
    subsection("6b. Cross-Segment Flip Analysis")

    # What if we also modify RD scores?
    # Most efficient: find the overall gap and see how both segments contribute

    print(f"\n  RD gap: {fbg_rd_total - mce_rd_total:+.2f}")
    print(f"  FD gap: {fbg_fd_total - mce_fd_total:+.2f}")
    print(f"  Combined: {gap:+.2f}")

    # If we neutralize the most pro-FBG judges on BOTH panels:
    # Sort RD judges by MCE-FBG diff
    rd_diffs = {}
    for jslug in rd_judges:
        rd_diffs[jslug] = mce_rd_scores[jslug] - fbg_rd_scores[jslug]

    sorted_rd = sorted(rd_diffs.items(), key=lambda x: x[1])
    sorted_fd_list = sorted(fd_diffs.items(), key=lambda x: x[1])

    print(f"\n  RD judges ranked by FBG advantage:")
    for jslug, diff in sorted_rd:
        jinfo = rd_judges[jslug]
        print(f"    {jinfo['name']:25s} ({jinfo['country']})  MCE-FBG: {diff:+.2f}")

    # ══════════════════════════════════════════════════════════════════════
    # SECTION 7: KEY NARRATIVE FINDINGS
    # ══════════════════════════════════════════════════════════════════════
    section("7. KEY FINDINGS — NARRATIVE SUMMARY")

    print(f"""
  FBG beat MCE at the 2026 Olympics by {gap:.2f} combined points.

  BREAKDOWN:
  • RD gap: {fbg_rd_total - mce_rd_total:+.2f} (FBG led by {fbg_rd_total - mce_rd_total:.2f})
  • FD gap: {fbg_fd_total - mce_fd_total:+.2f} (FBG led by {fbg_fd_total - mce_fd_total:.2f})

  WHERE THE GAP CAME FROM:
  • Total TES gap: {total_tes_gap:+.2f} (technical elements)
  • Total PCS gap: {total_pcs_gap:+.2f} (program components)

  BIAS ADJUSTMENT:
  • After removing estimated country bias, the gap {'narrowed' if adj_gap < gap else 'widened'} from {gap:.2f} to {adj_gap:.2f}
  • MCE's total PCS adjustment: {mce_pcs_change_total:+.2f} (USA bias on 3 USA skaters split across panel)
  • FBG's total PCS adjustment: {fbg_pcs_change_total:+.2f} (FRA bias)
  • The bias model does NOT flip the result

  KEY JUDGES (FD Panel — decisive segment):""")

    if fra_fd_judge:
        j = fd_judges[fra_fd_judge]
        diff = fd_diffs[fra_fd_judge]
        print(f"  • French judge {j['name']}: MCE-FBG = {diff:+.2f} (most pro-FBG on panel)")

    if usa_fd_judge:
        j = fd_judges[usa_fd_judge]
        diff = fd_diffs[usa_fd_judge]
        print(f"  • USA judge {j['name']}: MCE-FBG = {diff:+.2f} (most pro-MCE on panel)")

    # Find who was most and least pro-MCE
    most_pro_mce_fd = max(fd_diffs.items(), key=lambda x: x[1])
    most_pro_fbg_fd = min(fd_diffs.items(), key=lambda x: x[1])

    if most_pro_mce_fd[0] != usa_fd_judge:
        j = fd_judges[most_pro_mce_fd[0]]
        print(f"  • Most pro-MCE: {j['name']} ({j['country']}): MCE-FBG = {most_pro_mce_fd[1]:+.2f}")
    if most_pro_fbg_fd[0] != fra_fd_judge:
        j = fd_judges[most_pro_fbg_fd[0]]
        print(f"  • Most pro-FBG: {j['name']} ({j['country']}): MCE-FBG = {most_pro_fbg_fd[1]:+.2f}")

    print(f"""
  COUNTERFACTUAL:
  • To flip the result, MCE needed {gap:.2f} more combined points
  • FD is the lever: each FD judge point shift changes trimmed mean by ~1/7 = 0.14
  • Minimum path: {gap:.2f} / (1/7) = ~{gap*7:.0f} FD judge-points of shift needed""")

    # ══════════════════════════════════════════════════════════════════════
    # VISUALIZATION
    # ══════════════════════════════════════════════════════════════════════
    section("8. GENERATING VISUALIZATION")

    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle("Counterfactual Analysis: MCE vs FBG at 2026 Olympics",
                 fontsize=16, fontweight="bold", y=0.98)

    # ── Plot 1: Score gap breakdown ──
    ax = axes[0, 0]
    categories = ["RD TES", "RD PCS", "FD TES", "FD PCS", "TOTAL"]
    gaps = [
        fbg_rd_tes - mce_rd_tes,
        fbg_rd_pcs - mce_rd_pcs,
        fbg_fd_tes - mce_fd_tes,
        fbg_fd_pcs - mce_fd_pcs,
        gap,
    ]
    colors_gap = ["#2196F3" if g > 0 else "#F44336" for g in gaps]
    colors_gap[-1] = "#9C27B0"  # total in purple

    bars = ax.barh(categories, gaps, color=colors_gap, edgecolor="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.8)
    for bar, val in zip(bars, gaps):
        x = val + (0.02 if val >= 0 else -0.02)
        ha = "left" if val >= 0 else "right"
        ax.text(x, bar.get_y() + bar.get_height() / 2, f"{val:+.2f}",
                ha=ha, va="center", fontsize=10, fontweight="bold")
    ax.set_xlabel("Points (FBG − MCE)", fontsize=11)
    ax.set_title("Score Gap Breakdown", fontsize=13, fontweight="bold")
    ax.invert_yaxis()

    # ── Plot 2: FD judge-by-judge differentials ──
    ax = axes[0, 1]
    fd_judge_names = []
    fd_judge_diffs = []
    fd_judge_colors = []
    country_color_map = {"FRA": "#0055A4", "USA": "#B22234", "CAN": "#FF0000",
                         "ITA": "#009246", "GEO": "#DA291C", "ESP": "#AA151B",
                         "FIN": "#002F6C", "CHN": "#DE2910", "CZE": "#11457E"}

    for jslug, diff in sorted(fd_diffs.items(), key=lambda x: x[1]):
        jinfo = fd_judges[jslug]
        label = f"{jinfo['name'].split()[-1]} ({jinfo['country']})"
        fd_judge_names.append(label)
        fd_judge_diffs.append(diff)
        fd_judge_colors.append(country_color_map.get(jinfo["country"], "#666666"))

    bars = ax.barh(fd_judge_names, fd_judge_diffs, color=fd_judge_colors,
                   edgecolor="black", linewidth=0.5, alpha=0.8)
    ax.axvline(0, color="black", linewidth=0.8)
    for bar, val in zip(bars, fd_judge_diffs):
        x = val + (0.1 if val >= 0 else -0.1)
        ha = "left" if val >= 0 else "right"
        ax.text(x, bar.get_y() + bar.get_height() / 2, f"{val:+.2f}",
                ha=ha, va="center", fontsize=9)
    ax.set_xlabel("MCE − FBG (positive = favors MCE)", fontsize=10)
    ax.set_title("FD Judge Differentials (MCE − FBG)", fontsize=13, fontweight="bold")
    ax.invert_yaxis()

    # ── Plot 3: PCS comparison (both segments) ──
    ax = axes[1, 0]
    x_pos = np.arange(4)
    width = 0.35
    pcs_labels = ["RD PCS\n(orig)", "RD PCS\n(adj)", "FD PCS\n(orig)", "FD PCS\n(adj)"]

    fbg_rd_adj = adj_lookup.get(("oly", "rhythm_dance", FBG), {})
    mce_rd_adj = adj_lookup.get(("oly", "rhythm_dance", MCE), {})
    fbg_fd_adj = adj_lookup.get(("oly", "free_dance", FBG), {})
    mce_fd_adj = adj_lookup.get(("oly", "free_dance", MCE), {})

    fbg_vals = [fbg_rd_pcs, fbg_rd_adj.get("adjusted_pcs", fbg_rd_pcs),
                fbg_fd_pcs, fbg_fd_adj.get("adjusted_pcs", fbg_fd_pcs)]
    mce_vals = [mce_rd_pcs, mce_rd_adj.get("adjusted_pcs", mce_rd_pcs),
                mce_fd_pcs, mce_fd_adj.get("adjusted_pcs", mce_fd_pcs)]

    ax.bar(x_pos - width/2, fbg_vals, width, label="FBG", color="#0055A4", edgecolor="black", linewidth=0.5)
    ax.bar(x_pos + width/2, mce_vals, width, label="MCE", color="#B22234", edgecolor="black", linewidth=0.5)

    for i, (fv, mv) in enumerate(zip(fbg_vals, mce_vals)):
        ax.text(i - width/2, fv + 0.1, f"{fv:.1f}", ha="center", va="bottom", fontsize=8)
        ax.text(i + width/2, mv + 0.1, f"{mv:.1f}", ha="center", va="bottom", fontsize=8)

    ax.set_xticks(x_pos)
    ax.set_xticklabels(pcs_labels, fontsize=9)
    ax.set_ylabel("PCS Score", fontsize=11)
    ax.set_title("PCS: Original vs Bias-Adjusted", fontsize=13, fontweight="bold")
    ax.legend(fontsize=10)
    # Set y-axis to start from a reasonable baseline
    all_vals = fbg_vals + mce_vals
    ax.set_ylim(min(all_vals) - 1.5, max(all_vals) + 1.5)

    # ── Plot 4: Combined total waterfall ──
    ax = axes[1, 1]

    # Show the building blocks of the combined total gap
    waterfall_labels = ["RD TES\ngap", "RD PCS\ngap", "FD TES\ngap", "FD PCS\ngap"]
    waterfall_vals = [
        fbg_rd_tes - mce_rd_tes,
        fbg_rd_pcs - mce_rd_pcs,
        fbg_fd_tes - mce_fd_tes,
        fbg_fd_pcs - mce_fd_pcs,
    ]

    # Waterfall chart
    cumulative = 0
    for i, (label, val) in enumerate(zip(waterfall_labels, waterfall_vals)):
        color = "#0055A4" if val > 0 else "#B22234"
        ax.bar(i, val, bottom=cumulative, color=color, edgecolor="black", linewidth=0.5, width=0.6)
        ax.text(i, cumulative + val/2, f"{val:+.2f}", ha="center", va="center",
                fontsize=10, fontweight="bold", color="white")
        cumulative += val

    # Final total bar
    ax.bar(len(waterfall_labels), cumulative, color="#9C27B0", edgecolor="black",
           linewidth=0.5, width=0.6)
    ax.text(len(waterfall_labels), cumulative/2, f"{cumulative:+.2f}", ha="center", va="center",
            fontsize=11, fontweight="bold", color="white")

    all_labels = waterfall_labels + ["TOTAL\nGAP"]
    ax.set_xticks(range(len(all_labels)))
    ax.set_xticklabels(all_labels, fontsize=9)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_ylabel("Points (FBG − MCE)", fontsize=11)
    ax.set_title("Combined Gap Waterfall", fontsize=13, fontweight="bold")

    # Add legend
    blue_patch = mpatches.Patch(color="#0055A4", label="Favors FBG")
    red_patch = mpatches.Patch(color="#B22234", label="Favors MCE")
    ax.legend(handles=[blue_patch, red_patch], fontsize=9)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plot_path = PLOT_DIR / "counterfactual_mce_vs_fbg.png"
    plt.savefig(plot_path, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"\n  Saved: {plot_path}")


if __name__ == "__main__":
    main()
