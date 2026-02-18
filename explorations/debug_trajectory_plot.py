"""Two-panel trajectory plot: Free Dance GOE + PCS across 2025-26 season."""

import json
from datetime import datetime
from statistics import mean

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

DATA_PATH = "data/2526_detailed_scores.json"
OUT_PATH = "output/plots/fd_trajectory.png"

TEAMS = [
    ("laurence_fournier_beaudry_guillaume_cizeron", "Fournier-Beaudry / Cizeron", "#1a5276", "o"),
    ("madison_chock_evan_bates", "Chock / Bates", "#c0392b", "s"),
    ("piper_gilles_paul_poirier", "Gilles / Poirier", "#1e8449", "D"),
]

EVENT_NAMES = {
    "oqe": "OQE",
    "gpfra": "GP France",
    "gpchn": "GP China",
    "gpcan": "GP Canada",
    "gpusa": "GP USA",
    "gpfin": "GP Finland",
    "gpf": "GP Final",
    "ec": "Europeans",
    "olyt": "Oly Team",
    "oly": "Olympics",
    "4cc": "4 Continents",
}


def parse_date(s: str) -> datetime:
    return datetime.strptime(s, "%b %d, %Y")


def compute_avg_goe(skater: dict) -> float:
    """Mean GOE across all elements. Per element: mean of judge GOEs, then mean across elements."""
    element_avgs = []
    for el in skater["elements"]:
        judge_goes = list(el["goe"].values())
        element_avgs.append(mean(judge_goes))
    return mean(element_avgs)


def compute_avg_pcs(skater: dict) -> float:
    """Mean across all judges of (composition + presentation + skating_skills) / 3."""
    judge_avgs = []
    for marks in skater["pcs_components"].values():
        avg = (marks["composition"] + marks["presentation"] + marks["skating_skills"]) / 3
        judge_avgs.append(avg)
    return mean(judge_avgs)


def main():
    with open(DATA_PATH) as f:
        data = json.load(f)

    # Collect events that have free_dance and are in our EVENT_NAMES
    events = []
    for comp in data:
        key = comp["competition"]
        if key not in EVENT_NAMES:
            continue
        if "free_dance" not in comp.get("segments", {}):
            continue
        events.append(comp)

    events.sort(key=lambda c: parse_date(c["date"]))

    all_dates = [parse_date(e["date"]) for e in events]
    all_keys = [e["competition"] for e in events]

    # Build per-team series
    team_data = {}
    for slug, label, color, marker in TEAMS:
        dates, goe_vals, pcs_vals = [], [], []
        for comp in events:
            skaters = comp["segments"]["free_dance"]["skaters"]
            match = [s for s in skaters if s["slug"] == slug]
            if not match:
                continue
            sk = match[0]
            dates.append(parse_date(comp["date"]))
            goe_vals.append(compute_avg_goe(sk))
            pcs_vals.append(compute_avg_pcs(sk))
        team_data[slug] = {
            "label": label,
            "color": color,
            "marker": marker,
            "dates": dates,
            "goe": goe_vals,
            "pcs": pcs_vals,
        }

    # --- Plot ---
    fig, (ax_goe, ax_pcs) = plt.subplots(2, 1, figsize=(13, 8), sharex=True)
    fig.suptitle(
        "2025\u201326 Season: Free Dance Execution & Artistry",
        fontsize=15, fontweight="bold", y=0.97,
    )

    for ax in (ax_goe, ax_pcs):
        for d, key in zip(all_dates, all_keys):
            is_oly = key == "oly"
            ax.axvline(
                d,
                color="goldenrod" if is_oly else "#d5d8dc",
                linewidth=2.0 if is_oly else 0.8,
                zorder=0,
            )
        ax.yaxis.grid(True, color="#ededed", linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Plot lines
    for slug, label, color, marker in TEAMS:
        td = team_data[slug]
        if not td["dates"]:
            continue
        ax_goe.plot(
            td["dates"], td["goe"],
            color=td["color"], marker=td["marker"],
            markersize=6, linewidth=1.8, label=td["label"], zorder=3,
        )
        ax_pcs.plot(
            td["dates"], td["pcs"],
            color=td["color"], marker=td["marker"],
            markersize=6, linewidth=1.8, label=td["label"], zorder=3,
        )

    # Event name labels at the top of the GOE panel only
    goe_ymin, goe_ymax = ax_goe.get_ylim()
    for d, key in zip(all_dates, all_keys):
        ax_goe.text(
            d, goe_ymax + (goe_ymax - goe_ymin) * 0.03,
            EVENT_NAMES[key],
            rotation=90, ha="center", va="bottom",
            fontsize=8, color="#555555",
            clip_on=False,
        )

    ax_goe.set_ylabel("Avg GOE per Element", fontsize=11)
    ax_pcs.set_ylabel("Avg PCS Component Mark", fontsize=11)

    # X-axis formatting
    ax_pcs.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    ax_pcs.xaxis.set_major_locator(mdates.MonthLocator())
    plt.setp(ax_pcs.get_xticklabels(), rotation=0, ha="center", fontsize=9)

    # Legend in bottom-right of bottom panel only
    ax_pcs.legend(loc="lower right", fontsize=9, framealpha=0.9, edgecolor="#cccccc")

    fig.subplots_adjust(top=0.85, hspace=0.12)
    fig.savefig(OUT_PATH, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved to {OUT_PATH}")


if __name__ == "__main__":
    main()
