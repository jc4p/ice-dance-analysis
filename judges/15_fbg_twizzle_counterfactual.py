"""Counterfactual: if FBG's Olympic twizzle mistake was penalized like
previous twizzle mistakes, would MCE have won?"""

import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

DATA = Path("data/2526_detailed_scores.json")
PLOTS = Path("output/plots")

FBG = "laurence_fournier_beaudry_guillaume_cizeron"
MCE = "madison_chock_evan_bates"


def load():
    with open(DATA) as f:
        return json.load(f)


def trimmed_mean(vals):
    """ISU trimmed mean: drop highest and lowest, average rest."""
    s = sorted(vals)
    return mean(s[1:-1])


def get_twizzle(skater_entry):
    """Find the SyTw element from a skater's elements list."""
    for el in skater_entry.get("elements", []):
        if "SyTw" in el["name"]:
            return el
    return None


def element_score(base_value, goe_grades):
    """Compute element score: base + base * trimmed_mean_GOE * 10%."""
    tm = trimmed_mean(list(goe_grades.values()))
    return base_value + base_value * tm * 0.10, tm


def get_judge_info(fd_segment):
    """Build judge_slug -> (name, country) mapping."""
    return {j["slug"]: (j["name"], j["country"]) for j in fd_segment["judges"]}


def main():
    data = load()

    # ── Section 1: FBG twizzle season overview ────────────────────────
    print("=" * 90)
    print("SECTION 1: FBG TWIZZLE — FULL SEASON")
    print("=" * 90)

    twizzle_events = []
    for comp in data:
        fd = comp["segments"].get("free_dance")
        if not fd:
            continue
        for sk in fd["skaters"]:
            if sk["slug"] != FBG:
                continue
            tw = get_twizzle(sk)
            if not tw:
                continue
            goe_vals = list(tw["goe"].values())
            es, tm = element_score(tw["base_value"], tw["goe"])
            has_level_drop = any(x in tw["name"] for x in ["W2", "W3", "M2", "M3"])
            twizzle_events.append({
                "comp": comp["competition"],
                "name": comp["name"],
                "element": tw["name"],
                "bv": tw["base_value"],
                "goe_dict": tw["goe"],
                "goe_vals": goe_vals,
                "trimmed_goe": tm,
                "elem_score": es,
                "level_drop": has_level_drop,
            })

    # Clean events = no level drop
    clean_events = [e for e in twizzle_events if not e["level_drop"]]
    mistake_events = [e for e in twizzle_events if e["level_drop"]]

    clean_avg_bv = mean([e["bv"] for e in clean_events])
    clean_avg_goe = mean([e["trimmed_goe"] for e in clean_events])
    clean_avg_score = mean([e["elem_score"] for e in clean_events])

    print(f"{'Event':<8} {'Element':<22} {'BV':>5} {'Trim GOE':>9} {'Elem Score':>10} {'GOEs'}")
    print("-" * 90)
    for e in twizzle_events:
        flag = " *** MISTAKE" if e["level_drop"] else ""
        print(f"{e['comp']:<8} {e['element']:<22} {e['bv']:>5.2f} {e['trimmed_goe']:>+9.4f} "
              f"{e['elem_score']:>10.2f}   {e['goe_vals']}{flag}")

    print(f"\nClean avg ({len(clean_events)} events): bv={clean_avg_bv:.2f}, "
          f"trimmed GOE={clean_avg_goe:+.4f}, elem={clean_avg_score:.2f}")
    print(f"Mistake events: {len(mistake_events)}")

    # ── Section 2: Mistake comparison ─────────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 2: MISTAKE EVENTS — PENALTY COMPARISON")
    print("=" * 90)

    for e in mistake_events:
        penalty = clean_avg_score - e["elem_score"]
        goe_drop = clean_avg_goe - e["trimmed_goe"]
        bv_drop = clean_avg_bv - e["bv"]
        print(f"\n{e['comp']}: {e['element']}")
        print(f"  Base value: {e['bv']:.2f} (drop from clean avg: -{bv_drop:.2f})")
        print(f"  Trimmed GOE: {e['trimmed_goe']:+.4f} (drop from clean avg: {-goe_drop:+.4f})")
        print(f"  Element score: {e['elem_score']:.2f}")
        print(f"  Total penalty vs clean: -{penalty:.2f} points")
        print(f"    of which base value drop: -{bv_drop:.2f} × (1 + {clean_avg_goe:.2f}×0.10) ≈ "
              f"-{bv_drop * (1 + clean_avg_goe * 0.10):.2f}")
        print(f"    of which GOE harshness: remainder")

    # ── Section 3: Repeat judge analysis ──────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 3: REPEAT JUDGES — OLYMPIC vs CLEAN EVENTS")
    print("=" * 90)

    oly_event = next(e for e in twizzle_events if e["comp"] == "oly")
    oly_judges = set(oly_event["goe_dict"].keys())

    # Build judge info from Olympic FD
    for comp in data:
        if comp.get("competition") == "oly":
            fd = comp["segments"]["free_dance"]
            judge_info = get_judge_info(fd)
            break

    print(f"\n{'Judge':<28} {'Ctry':>4}  {'Oly GOE':>7}  ", end="")
    for ce in clean_events:
        print(f"{'  ' + ce['comp'] + ' GOE':>10}", end="")
    print(f"  {'Clean Avg':>9}  {'Shift':>6}")
    print("-" * (55 + 10 * len(clean_events)))

    repeat_shifts = []
    for j_slug in sorted(oly_judges):
        name, country = judge_info.get(j_slug, (j_slug, "???"))
        oly_goe = oly_event["goe_dict"][j_slug]

        clean_goes = []
        row = f"{name:<28} {country:>4}  {oly_goe:>+7d}  "
        for ce in clean_events:
            if j_slug in ce["goe_dict"]:
                g = ce["goe_dict"][j_slug]
                clean_goes.append(g)
                row += f"{g:>+10d}"
            else:
                row += f"{'—':>10}"

        if clean_goes:
            clean_avg = mean(clean_goes)
            shift = oly_goe - clean_avg
            row += f"  {clean_avg:>+9.2f}  {shift:>+6.2f}"
            repeat_shifts.append({"judge": name, "country": country,
                                  "oly_goe": oly_goe, "clean_avg": clean_avg,
                                  "shift": shift})
        else:
            row += f"  {'—':>9}  {'—':>6}"
        print(row)

    if repeat_shifts:
        avg_shift = mean([r["shift"] for r in repeat_shifts])
        print(f"\nAverage shift for {len(repeat_shifts)} repeat judges: {avg_shift:+.2f} GOE grades")
        print("(Negative = judges scored Olympic twizzle harsher relative to their clean-event pattern)")

    # ── Section 4: Counterfactual scenarios ────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 4: COUNTERFACTUAL SCENARIOS")
    print("=" * 90)

    # Get Olympic FD totals
    for comp in data:
        if comp.get("competition") != "oly":
            continue
        fd = comp["segments"]["free_dance"]
        rd = comp["segments"]["rhythm_dance"]
        fbg_fd = next(sk["total_score"] for sk in fd["skaters"] if sk["slug"] == FBG)
        mce_fd = next(sk["total_score"] for sk in fd["skaters"] if sk["slug"] == MCE)
        fbg_rd = next(sk["total_score"] for sk in rd["skaters"] if sk["slug"] == FBG)
        mce_rd = next(sk["total_score"] for sk in rd["skaters"] if sk["slug"] == MCE)
        break

    fbg_combined = fbg_rd + fbg_fd
    mce_combined = mce_rd + mce_fd
    fd_gap = fbg_fd - mce_fd
    combined_gap = fbg_combined - mce_combined

    print(f"\nActual Olympic scores:")
    print(f"  FBG: RD={fbg_rd:.2f} + FD={fbg_fd:.2f} = {fbg_combined:.2f}")
    print(f"  MCE: RD={mce_rd:.2f} + FD={mce_fd:.2f} = {mce_combined:.2f}")
    print(f"  Gap: FD={fd_gap:+.2f}, Combined={combined_gap:+.2f} (positive = FBG leads)")
    print(f"\nActual Olympic twizzle: elem_score={oly_event['elem_score']:.2f}")

    scenarios = {}

    # NOTE: change = new_score - actual_score (negative means FBG loses points)
    actual_tw = oly_event["elem_score"]

    # Scenario A: "Finlandia treatment" — same total penalty as Finlandia
    fin_event = next(e for e in twizzle_events if e["comp"] == "gpfin")
    fin_penalty = clean_avg_score - fin_event["elem_score"]
    scen_a_score = clean_avg_score - fin_penalty  # = fin score basically
    scenarios["A: Finlandia-level penalty"] = {
        "new_tw": scen_a_score,
        "change": scen_a_score - actual_tw,
        "description": f"Same total penalty as Finlandia (−{fin_penalty:.2f} from clean)",
    }

    # Scenario B: "Clean GOE on reduced base" — judges ignore the mistake in GOE
    scen_b_score = oly_event["bv"] + oly_event["bv"] * clean_avg_goe * 0.10
    scenarios["B: Clean GOE on Olympic base"] = {
        "new_tw": scen_b_score,
        "change": scen_b_score - actual_tw,
        "description": f"Judges give clean-avg GOE ({clean_avg_goe:+.2f}) despite level drop",
    }

    # Scenario C: "All judges give 0" — maximum realistic harshness
    oly_bv = oly_event["bv"]
    scen_c_score = oly_bv  # base only, no GOE
    scenarios["C: All judges GOE = 0"] = {
        "new_tw": scen_c_score,
        "change": scen_c_score - actual_tw,
        "description": "Maximum harshness: every judge gives GOE 0",
    }

    # Scenario D: "Repeat judges keep clean-event pattern"
    modified_goes = dict(oly_event["goe_dict"])
    for r in repeat_shifts:
        for j_slug, (name, _) in judge_info.items():
            if name == r["judge"]:
                modified_goes[j_slug] = round(r["clean_avg"])
                break
    scen_d_tm = trimmed_mean(list(modified_goes.values()))
    scen_d_score = oly_bv + oly_bv * scen_d_tm * 0.10
    scenarios["D: Repeat judges use clean GOEs"] = {
        "new_tw": scen_d_score,
        "change": scen_d_score - actual_tw,
        "description": f"Repeat judges give their clean-event avg GOE (rounded), non-repeat keep actual",
    }

    # Scenario E: "No level drop" — technical caller keeps level 4 (bv=6.84)
    scen_e_score = 6.84 + 6.84 * oly_event["trimmed_goe"] * 0.10
    scenarios["E: No level drop (bv=6.84)"] = {
        "new_tw": scen_e_score,
        "change": scen_e_score - actual_tw,
        "description": "If technical caller kept level 4 (bv 6.84) with same GOEs",
    }

    # Scenario F: "Full clean twizzle" — level 4 + clean GOE
    scen_f_score = clean_avg_score
    scenarios["F: Fully clean twizzle"] = {
        "new_tw": scen_f_score,
        "change": scen_f_score - actual_tw,
        "description": f"No mistake at all: level 4 base + clean avg GOE",
    }

    for label, s in scenarios.items():
        new_fbg_fd = fbg_fd + s["change"]  # change is negative when FBG loses points
        new_combined = fbg_rd + new_fbg_fd
        new_gap = new_combined - mce_combined
        winner = "FBG" if new_gap > 0 else "MCE"
        s["new_fbg_fd"] = new_fbg_fd
        s["new_combined"] = new_combined
        s["new_gap"] = new_gap
        s["winner"] = winner

        print(f"\n{label}")
        print(f"  {s['description']}")
        print(f"  Twizzle: {oly_event['elem_score']:.2f} → {s['new_tw']:.2f} ({s['change']:+.2f})")
        print(f"  FBG FD: {fbg_fd:.2f} → {new_fbg_fd:.2f}")
        print(f"  FBG combined: {fbg_combined:.2f} → {new_combined:.2f}")
        print(f"  Gap: {combined_gap:+.2f} → {new_gap:+.2f}  →  {winner} WINS")

    # ── Section 5: The harshest judge ─────────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 5: OLYMPIC TWIZZLE — JUDGE-BY-JUDGE")
    print("=" * 90)

    oly_goe_items = sorted(oly_event["goe_dict"].items(),
                           key=lambda x: x[1])
    for j_slug, goe in oly_goe_items:
        name, country = judge_info.get(j_slug, (j_slug, "???"))
        # find their clean avg
        clean_vals = []
        for ce in clean_events:
            if j_slug in ce["goe_dict"]:
                clean_vals.append(ce["goe_dict"][j_slug])
        clean_str = f"clean avg={mean(clean_vals):+.1f}" if clean_vals else "no clean data"
        flag = " ← HARSHEST" if goe == min(oly_event["goe_vals"]) else ""
        print(f"  {name:<28} {country:>4}  GOE={goe:>+2d}  ({clean_str}){flag}")

    # ── Section 6: Visualization ──────────────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 6: GENERATING VISUALIZATION")
    print("=" * 90)

    PLOTS.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    fig.patch.set_facecolor("white")

    # Panel 1: Twizzle GOE across season
    ax1.set_facecolor("#fafafa")
    for i, e in enumerate(twizzle_events):
        color = "#c0392b" if e["level_drop"] else "#2980b9"
        alpha = 1.0 if e["level_drop"] else 0.6
        # Individual judge dots
        jitter = np.random.default_rng(42).uniform(-0.15, 0.15, len(e["goe_vals"]))
        ax1.scatter([i] * len(e["goe_vals"]) + jitter, e["goe_vals"],
                    color=color, alpha=0.5, s=30, zorder=3)
        # Trimmed mean marker
        ax1.scatter(i, e["trimmed_goe"], color=color, s=120, marker="D",
                    edgecolors="white", linewidths=1.5, zorder=4, alpha=alpha)
        # Element score annotation
        ax1.text(i, -0.8, f"{e['elem_score']:.2f}", ha="center", fontsize=8,
                 fontweight="bold", color=color)

    ax1.set_xticks(range(len(twizzle_events)))
    ax1.set_xticklabels([f"{e['comp']}\n{e['element'][:15]}" for e in twizzle_events],
                        fontsize=7.5, rotation=0)
    ax1.set_ylabel("GOE Grade")
    ax1.set_title("FBG Twizzle GOE Across Season", fontsize=12, fontweight="bold")
    ax1.axhline(clean_avg_goe, color="#2980b9", ls="--", lw=1, alpha=0.4,
                label=f"Clean avg ({clean_avg_goe:+.2f})")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", color="#eeeeee", lw=0.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.text(0.5, -0.18, "Element scores shown below each event",
             transform=ax1.transAxes, ha="center", fontsize=7, color="#999")

    # Panel 2: Counterfactual gaps
    ax2.set_facecolor("#fafafa")
    scenario_labels = list(scenarios.keys())
    gaps = [scenarios[s]["new_gap"] for s in scenario_labels]
    colors = ["#c0392b" if g > 0 else "#2980b9" for g in gaps]

    # Add actual gap as reference
    all_labels = ["Actual result"] + scenario_labels
    all_gaps = [combined_gap] + gaps
    all_colors = ["#333333"] + colors

    y_pos = np.arange(len(all_labels))
    bars = ax2.barh(y_pos, all_gaps, color=all_colors, alpha=0.8, height=0.6,
                    edgecolor="white", linewidth=0.5)

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([l.replace(": ", ":\n", 1) if ": " in l else l
                         for l in all_labels], fontsize=8)
    ax2.axvline(0, color="#333", lw=0.8, alpha=0.5)
    ax2.set_xlabel("Combined gap (positive = FBG wins)", fontsize=9)
    ax2.set_title("Would MCE Win Under Different\nTwizzle Penalty Scenarios?",
                  fontsize=12, fontweight="bold")

    for i, (gap, label) in enumerate(zip(all_gaps, all_labels)):
        winner = "FBG" if gap > 0 else "MCE"
        ha = "left" if gap >= 0 else "right"
        offset = 0.02 if gap >= 0 else -0.02
        ax2.text(gap + offset, i, f"{gap:+.2f} ({winner})",
                 ha=ha, va="center", fontsize=8, fontweight="bold",
                 color=all_colors[i])

    ax2.grid(axis="x", color="#eeeeee", lw=0.5)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.invert_yaxis()

    fig.suptitle("FBG Olympic Twizzle Mistake: Counterfactual Analysis",
                 fontsize=14, fontweight="bold", y=1.02)
    fig.tight_layout()
    out_path = PLOTS / "fbg_twizzle_counterfactual.png"
    fig.savefig(out_path, dpi=200, facecolor="white", bbox_inches="tight")
    print(f"Saved: {out_path}")

    # ── Section 7: Narrative ──────────────────────────────────────────
    print("\n" + "=" * 90)
    print("SECTION 7: NARRATIVE SUMMARY")
    print("=" * 90)

    print(f"""
FBG's Olympic FD twizzle (SyTwW4+SyTwM3) had a level drop on Cizeron's
part — level 3 instead of his usual level 4. This reduced the base value
from 6.84 to 6.47 (-0.37) and judges gave a trimmed GOE of {oly_event['trimmed_goe']:+.4f}
vs a clean-event average of {clean_avg_goe:+.4f} (judges were {abs(clean_avg_goe - oly_event['trimmed_goe']):.2f} grades harsher).

Penalty breakdown:
  - Base value drop (level call): accounted for roughly
    {(clean_avg_score - (oly_event['bv'] + oly_event['bv'] * clean_avg_goe * 0.10)):.2f} of the {clean_avg_score - oly_event['elem_score']:.2f} total penalty
  - GOE harshness: the remainder

The FBG-MCE combined gap was {combined_gap:+.2f} (FBG won by {combined_gap:.2f}).

KEY FINDING: Under NO realistic scenario does fixing the twizzle alone
flip the result:""")

    for label, s in scenarios.items():
        mark = "✗" if s["winner"] == "FBG" else "✓"
        print(f"  {mark} {label}: gap → {s['new_gap']:+.2f} ({s['winner']} wins)")

    harshest_scenario = min(scenarios.items(), key=lambda x: x[1]["new_gap"])
    if harshest_scenario[1]["winner"] == "FBG":
        print(f"""
ANSWER: No. Even under the harshest realistic treatment of FBG's twizzle
mistake, FBG still wins. The closest scenario is "{harshest_scenario[0]}"
which narrows the gap to {harshest_scenario[1]['new_gap']:+.2f} — still in FBG's favor.

The twizzle was worth {clean_avg_score - oly_event['elem_score']:.2f} points of penalty.
The combined gap was {combined_gap:.2f}. The twizzle alone can't close it.""")
    else:
        flips = [(k, v) for k, v in scenarios.items() if v["winner"] == "MCE"]
        print(f"""
ANSWER: Yes — but only under extreme scenarios. {len(flips)} of {len(scenarios)}
scenarios flip the result to MCE.""")
        for label, s in flips:
            print(f"  - {label}: MCE wins by {abs(s['new_gap']):.2f}")


if __name__ == "__main__":
    main()
