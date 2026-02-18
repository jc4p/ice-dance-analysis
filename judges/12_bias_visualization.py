"""Create a publication-quality visualization of country bias in ice dancing judging."""

import json
from pathlib import Path

import arviz as az
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

OUTPUT = Path("output")
PLOTS = OUTPUT / "plots"


def load_data():
    df = pd.read_parquet("data/pcs_observations.parquet")
    coords = json.load(open("data/coords.json"))
    idata = az.from_netcdf("output/model_2_idata.nc")
    return df, coords, idata


def compute_country_stats(df, coords, idata):
    """Extract posterior summaries for each country with same-country obs."""
    beta = idata.posterior["country_bias"]
    countries = coords["judge_countries"]

    rows = []
    for i, c in enumerate(countries):
        n_same = int(df[(df["judge_country"] == c) & (df["same_country"] == 1)].shape[0])
        if n_same == 0:
            continue

        samples = beta.isel(judge_country=i).values.flatten()
        mean = float(np.mean(samples))
        hdi_94_lo, hdi_94_hi = np.percentile(samples, [3, 97])
        hdi_50_lo, hdi_50_hi = np.percentile(samples, [25, 75])
        p_pos = float(np.mean(samples > 0))

        rows.append({
            "country": c,
            "mean": mean,
            "hdi_94_lo": hdi_94_lo,
            "hdi_94_hi": hdi_94_hi,
            "hdi_50_lo": hdi_50_lo,
            "hdi_50_hi": hdi_50_hi,
            "p_pos": p_pos,
            "n_same": n_same,
            "significant": hdi_94_lo > 0 or hdi_94_hi < 0,
        })

    stats = pd.DataFrame(rows).sort_values("mean", ascending=True).reset_index(drop=True)
    return stats


def get_mu_bias_stats(idata):
    """Get overall mean bias posterior stats."""
    mu_samples = idata.posterior["mu_bias"].values.flatten()
    return {
        "mean": float(np.mean(mu_samples)),
        "hdi_lo": float(np.percentile(mu_samples, 3)),
        "hdi_hi": float(np.percentile(mu_samples, 97)),
    }


def bias_color(mean_val, p_pos):
    """Return color based on bias direction and confidence."""
    if mean_val > 0:
        # Warm: more confident → more saturated orange/red
        intensity = min(1.0, p_pos)
        r = 0.85 + 0.15 * intensity
        g = 0.25 + 0.35 * (1 - intensity)
        b = 0.15 + 0.25 * (1 - intensity)
        return (r, g, b)
    else:
        # Cool: more confident → more saturated blue/teal
        intensity = min(1.0, 1 - p_pos)
        r = 0.15 + 0.35 * (1 - intensity)
        g = 0.35 + 0.25 * (1 - intensity)
        b = 0.70 + 0.30 * intensity
        return (r, g, b)


def p_pos_label(p):
    """Format P(β>0) with color."""
    if p >= 0.97:
        return f"{p:.2f}", "#b33a2a"
    elif p >= 0.90:
        return f"{p:.2f}", "#d4713a"
    elif p <= 0.03:
        return f"{p:.2f}", "#1a6b8a"
    elif p <= 0.10:
        return f"{p:.2f}", "#3a8aaa"
    else:
        return f"{p:.2f}", "#888888"


def plot_country_bias_scorecard(stats, mu_stats, output_path):
    """Create the main hero visualization."""
    n = len(stats)

    fig, ax = plt.subplots(figsize=(11, 8.5))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#fafafa")

    y_positions = np.arange(n)

    # --- μ_bias vertical band ---
    ax.axvspan(mu_stats["hdi_lo"], mu_stats["hdi_hi"],
               color="#4caf50", alpha=0.08, zorder=0)
    ax.axvline(mu_stats["mean"], color="#4caf50", ls="--", lw=1.2, alpha=0.6, zorder=1)

    # --- Zero line ---
    ax.axvline(0, color="#333333", ls="-", lw=0.8, alpha=0.4, zorder=1)

    # --- Alternating row backgrounds ---
    for i in range(n):
        if i % 2 == 0:
            ax.axhspan(i - 0.4, i + 0.4, color="#f0f0f0", alpha=0.5, zorder=0)

    # --- Plot each country ---
    for i, row in stats.iterrows():
        y = i
        color = bias_color(row["mean"], row["p_pos"])
        dark_color = tuple(c * 0.85 for c in color)

        # 94% HDI — thin line
        ax.plot([row["hdi_94_lo"], row["hdi_94_hi"]], [y, y],
                color=color, lw=1.5, alpha=0.6, zorder=2, solid_capstyle="round")

        # 50% HDI — thick bar
        ax.plot([row["hdi_50_lo"], row["hdi_50_hi"]], [y, y],
                color=color, lw=5, alpha=0.85, zorder=3, solid_capstyle="round")

        # Mean — dot with edge
        ax.scatter(row["mean"], y, s=50, color=color, edgecolors="white",
                   linewidths=1.2, zorder=4)

        # Significance marker — bold country label if 94% HDI excludes zero
        fontweight = "bold" if row["significant"] else "normal"
        alpha = 1.0 if row["significant"] else 0.65
        ax.text(-1.55, y, row["country"], ha="right", va="center",
                fontsize=10, fontweight=fontweight, alpha=alpha,
                fontfamily="monospace", color=dark_color)

        # Right-side annotations
        # P(β>0)
        p_text, p_color = p_pos_label(row["p_pos"])
        ax.text(1.55, y, p_text, ha="center", va="center",
                fontsize=8, color=p_color, fontfamily="monospace")

        # n observations
        ax.text(1.85, y, f"n={row['n_same']:>3d}", ha="left", va="center",
                fontsize=7.5, color="#999999", fontfamily="monospace")

    # --- Column headers for right annotations ---
    ax.text(1.55, n + 0.3, "P(β>0)", ha="center", va="bottom",
            fontsize=8, fontweight="bold", color="#666666", fontfamily="monospace")
    ax.text(1.85, n + 0.3, "obs", ha="left", va="bottom",
            fontsize=8, fontweight="bold", color="#666666", fontfamily="monospace")

    # --- Callout annotations for key findings ---
    # Find ITA and CHN positions
    ita_row = stats[stats["country"] == "ITA"].iloc[0]
    ita_y = stats[stats["country"] == "ITA"].index[0]
    chn_row = stats[stats["country"] == "CHN"].iloc[0]
    chn_y = stats[stats["country"] == "CHN"].index[0]

    # ITA callout — place in negative-x space (empty area) pointing right to ITA dot
    ax.annotate(
        f"Italy: +{ita_row['mean']:.2f} SD\nStrongest home bias",
        xy=(ita_row["hdi_50_lo"], ita_y),
        xytext=(-0.65, ita_y - 0.1),
        fontsize=8, fontweight="bold", color="#b33a2a",
        arrowprops=dict(arrowstyle="-|>", color="#b33a2a", lw=1.2,
                        connectionstyle="arc3,rad=-0.15"),
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#b33a2a", alpha=0.9),
        zorder=5,
    )

    # CHN callout — place in positive-x space (empty area) pointing left to CHN dot
    ax.annotate(
        f"China: {chn_row['mean']:.2f} SD\nUnderscores own skaters",
        xy=(chn_row["hdi_50_hi"], chn_y),
        xytext=(0.55, chn_y + 0.1),
        fontsize=8, fontweight="bold", color="#1a6b8a",
        arrowprops=dict(arrowstyle="-|>", color="#1a6b8a", lw=1.2,
                        connectionstyle="arc3,rad=0.15"),
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#1a6b8a", alpha=0.9),
        zorder=5,
    )

    # --- μ_bias label ---
    ax.text(mu_stats["mean"] + 0.02, n + 0.1,
            f"avg bias μ = {mu_stats['mean']:+.2f}",
            fontsize=7.5, color="#4caf50", fontweight="bold",
            va="bottom", ha="left")

    # --- Axis formatting ---
    ax.set_xlim(-1.4, 1.5)
    ax.set_ylim(-0.8, n + 0.8)
    ax.set_yticks([])  # We're drawing labels manually
    ax.set_xlabel("Same-country bias estimate (standard deviations from panel mean)",
                  fontsize=10, labelpad=10)

    # Light grid
    ax.grid(axis="x", color="#dddddd", lw=0.5, zorder=0)
    ax.tick_params(axis="x", labelsize=9)

    # Spines
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")

    # --- Title ---
    fig.text(0.08, 0.97,
             "Which Countries Inflate Their Own Skaters' Scores?",
             fontsize=15, fontweight="bold", va="top", ha="left",
             color="#222222")
    fig.text(0.08, 0.935,
             "Bayesian estimates of same-country judging bias in ice dancing PCS  |  2025-26 ISU season  |  22 countries",
             fontsize=9, va="top", ha="left", color="#777777")

    # --- Legend / footnote ---
    fig.text(0.08, 0.02,
             "Thick bar = 50% credible interval  ·  Thin line = 94% HDI  ·  Dot = posterior mean  ·  "
             "Bold = 94% HDI excludes zero  ·  Green band = overall mean bias μ",
             fontsize=7, color="#999999", va="bottom", ha="left")
    fig.text(0.92, 0.02,
             "Model: hierarchical Bayesian MFRM  ·  4 chains × 2,000 draws",
             fontsize=7, color="#999999", va="bottom", ha="right")

    fig.subplots_adjust(left=0.12, right=0.88, top=0.90, bottom=0.08)
    fig.savefig(output_path, dpi=200, facecolor="white", bbox_inches="tight")
    print(f"Saved: {output_path}")


def plot_bias_impact_olympics(idata, coords, df, output_path):
    """Small companion plot: how much PCS each country gains at the Olympics."""
    adjusted = json.load(open("output/adjusted_scores.json"))
    results_df = pd.DataFrame(adjusted["results"])

    if len(results_df) == 0:
        print("No adjusted scores data, skipping Olympics impact plot")
        return

    # Filter to Olympics only
    oly = results_df[results_df["event"] == "oly"].copy()
    if len(oly) == 0:
        print("No Olympics data in adjusted scores, skipping")
        return

    # Get per-skater total PCS change (sum across segments)
    skater_changes = oly.groupby(["skater_slug", "skater_country"]).agg(
        total_change=("pcs_change", "sum"),
        orig_total=("original_pcs", "sum"),
    ).reset_index()
    skater_changes = skater_changes.sort_values("total_change", ascending=True)

    # Only show top/bottom movers
    movers = skater_changes[skater_changes["total_change"] != 0].copy()
    if len(movers) == 0:
        print("No PCS changes at Olympics, skipping")
        return

    movers = movers.sort_values("total_change")

    n_movers = len(movers)
    fig_h = max(4, 0.4 * n_movers + 1.5)
    fig, ax = plt.subplots(figsize=(10, fig_h))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("#fafafa")

    y = np.arange(n_movers)
    colors = ["#1a6b8a" if v < 0 else "#b33a2a" for v in movers["total_change"]]

    ax.barh(y, movers["total_change"], color=colors, alpha=0.8, height=0.65,
            edgecolor="white", linewidth=0.5)

    # Build clean labels for y-axis
    labels = []
    for _, row in movers.iterrows():
        name = row["skater_slug"].replace("_", " ").title()
        if len(name) > 35:
            name = name[:33] + "…"
        labels.append(f"{name} ({row['skater_country']})")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.5, color="#444444")

    # Value annotations at end of each bar
    for i, (_, row) in enumerate(movers.iterrows()):
        offset = -0.02 if row["total_change"] < 0 else 0.02
        ha = "right" if row["total_change"] < 0 else "left"
        ax.text(row["total_change"] + offset, i,
                f"{row['total_change']:+.2f}",
                ha=ha, va="center", fontsize=7, fontweight="bold",
                color=colors[i])

    ax.axvline(0, color="#333333", lw=0.8, alpha=0.4)
    ax.set_xlabel("Total PCS change after bias adjustment (RD + FD)", fontsize=9, labelpad=8)
    x_min = min(movers["total_change"])
    x_max = max(movers["total_change"])
    ax.set_xlim(x_min * 1.25 - 0.05, x_max * 1.25 + 0.15)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color="#eeeeee", lw=0.5)
    ax.tick_params(axis="y", length=0)

    fig.text(0.50, 0.98,
             "Olympics 2026: PCS Impact of Bias Adjustment",
             fontsize=13, fontweight="bold", va="top", ha="center", color="#222222")
    fig.text(0.50, 0.955,
             "How much each skater's total PCS would change if same-country bias were removed",
             fontsize=8.5, va="top", ha="center", color="#777777")
    fig.text(0.12, 0.015,
             "Negative = score decreases after removing home bias  ·  Only skaters with non-zero changes shown",
             fontsize=7, color="#999999", va="bottom", ha="left")

    fig.subplots_adjust(left=0.38, right=0.92, top=0.91, bottom=0.08)
    fig.savefig(output_path, dpi=200, facecolor="white", bbox_inches="tight")
    print(f"Saved: {output_path}")


def main():
    print("Loading data...")
    df, coords, idata = load_data()

    print("Computing country statistics...")
    stats = compute_country_stats(df, coords, idata)
    mu_stats = get_mu_bias_stats(idata)

    print(f"\nCountry bias summary ({len(stats)} countries with same-country obs):")
    print(f"  μ_bias = {mu_stats['mean']:+.3f} [{mu_stats['hdi_lo']:+.3f}, {mu_stats['hdi_hi']:+.3f}]")
    print(f"  Strongest positive: {stats.iloc[-1]['country']} ({stats.iloc[-1]['mean']:+.3f})")
    print(f"  Strongest negative: {stats.iloc[0]['country']} ({stats.iloc[0]['mean']:+.3f})")
    sig_count = stats["significant"].sum()
    print(f"  Significant (94% HDI excludes 0): {sig_count}/{len(stats)} countries")

    PLOTS.mkdir(parents=True, exist_ok=True)

    print("\nGenerating country bias scorecard...")
    plot_country_bias_scorecard(stats, mu_stats, PLOTS / "country_bias_scorecard.png")

    print("Generating Olympics impact plot...")
    plot_bias_impact_olympics(idata, coords, df, PLOTS / "olympics_bias_impact.png")

    print("\nDone! Generated plots:")
    print(f"  {PLOTS / 'country_bias_scorecard.png'}")
    print(f"  {PLOTS / 'olympics_bias_impact.png'}")


if __name__ == "__main__":
    main()
