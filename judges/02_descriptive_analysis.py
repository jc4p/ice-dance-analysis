"""
02_descriptive_analysis.py — Model-free baseline bias analysis.

Input:  data/pcs_observations.parquet
Output: output/descriptive_bias.json + output/plots/*.png
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
DATA_PATH = Path("data/pcs_observations.parquet")
OUTPUT_DIR = Path("output")
PLOT_DIR = OUTPUT_DIR / "plots"
OUTPUT_DIR.mkdir(exist_ok=True)
PLOT_DIR.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(42)
N_PERMUTATIONS = 10_000
MIN_SAME_COUNTRY_OBS = 5  # for per-country bar chart
N_BOOTSTRAP = 2_000

# Consistent style
sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
COLORS = {"same": "#e74c3c", "other": "#3498db", "fr_usa": "#e67e22", "neutral": "#7f8c8d"}

df = pd.read_parquet(DATA_PATH)
assert df["z_score"].notna().all(), "Missing z_scores"
print(f"Loaded {len(df):,} PCS observations")

# ---------------------------------------------------------------------------
# 1. Panel deviation analysis
# ---------------------------------------------------------------------------

z_same = df.loc[df["same_country"] == 1, "z_score"].values
z_other = df.loc[df["same_country"] == 0, "z_score"].values
mean_same = z_same.mean()
mean_other = z_other.mean()
observed_diff = mean_same - mean_other

# Permutation test
same_country_arr = df["same_country"].values.copy()
z_all = df["z_score"].values
n_same = int(same_country_arr.sum())

perm_diffs = np.empty(N_PERMUTATIONS)
for i in range(N_PERMUTATIONS):
    shuffled = RNG.permutation(same_country_arr)
    mask = shuffled == 1
    perm_diffs[i] = z_all[mask].mean() - z_all[~mask].mean()

# Two-sided p-value
p_value = (np.abs(perm_diffs) >= np.abs(observed_diff)).mean()

# FR judging USA
z_fr_usa = df.loc[df["fr_judging_usa"] == 1, "z_score"].values
z_fr_other = df.loc[(df["judge_country"] == "FRA") & (df["fr_judging_usa"] == 0), "z_score"].values
mean_fr_usa = z_fr_usa.mean()
mean_fr_other = z_fr_other.mean()

print("\n=== PANEL DEVIATION ANALYSIS ===")
print(f"Same-country   (n={len(z_same):,}): mean z = {mean_same:+.4f}")
print(f"Other-country  (n={len(z_other):,}): mean z = {mean_other:+.4f}")
print(f"Difference: {observed_diff:+.4f}")
print(f"Permutation p-value (two-sided, {N_PERMUTATIONS:,} perms): {p_value:.4f}")
print(f"\nFR→USA  (n={len(z_fr_usa)}): mean z = {mean_fr_usa:+.4f}")
print(f"FR→other (n={len(z_fr_other)}): mean z = {mean_fr_other:+.4f}")

# ---------------------------------------------------------------------------
# 2. Per-country panel deviations
# ---------------------------------------------------------------------------

# Countries that have at least 1 same-country observation
same_countries = df.loc[df["same_country"] == 1, "judge_country"].unique()

per_country = []
for country in sorted(same_countries):
    mask_country = df["judge_country"] == country
    mask_same = mask_country & (df["same_country"] == 1)
    mask_other = mask_country & (df["same_country"] == 0)

    z_s = df.loc[mask_same, "z_score"].values
    z_o = df.loc[mask_other, "z_score"].values

    per_country.append({
        "country": country,
        "mean_same": float(z_s.mean()),
        "mean_other": float(z_o.mean()),
        "bias": float(z_s.mean() - z_o.mean()),
        "n_same_country": len(z_s),
        "n_other": len(z_o),
    })

per_country.sort(key=lambda x: x["bias"], reverse=True)

print("\n=== PER-COUNTRY BIAS ESTIMATES ===")
print(f"{'Country':<8} {'Bias':>8} {'Mean Same':>10} {'Mean Other':>10} {'N Same':>7}")
print("-" * 50)
for row in per_country:
    print(f"{row['country']:<8} {row['bias']:>+8.4f} {row['mean_same']:>+10.4f} "
          f"{row['mean_other']:>+10.4f} {row['n_same_country']:>7}")

# ---------------------------------------------------------------------------
# 3. Judge-country × skater-country crosstab
# ---------------------------------------------------------------------------

crosstab = pd.crosstab(df["judge_country"], df["skater_country"])
crosstab_dict = {
    jc: {sc: int(v) for sc, v in row.items() if v > 0}
    for jc, row in crosstab.iterrows()
}

print(f"\n=== CROSSTAB ===")
print(f"Judge countries: {crosstab.shape[0]}, Skater countries: {crosstab.shape[1]}")
print(f"Non-zero cells: {(crosstab > 0).sum().sum()} / {crosstab.shape[0] * crosstab.shape[1]}")

# ---------------------------------------------------------------------------
# 4. Plots
# ---------------------------------------------------------------------------

# 4a. z-score distribution
fig, ax = plt.subplots(figsize=(8, 5))
ax.hist(df["z_score"], bins=60, color=COLORS["neutral"], edgecolor="white", alpha=0.8)
ax.axvline(0, color="black", linestyle="--", linewidth=1)
ax.set_xlabel("z-score (deviation from panel mean)")
ax.set_ylabel("Count")
ax.set_title("Distribution of PCS z-scores")
fig.tight_layout()
fig.savefig(PLOT_DIR / "z_score_distribution.png", dpi=150)
plt.close(fig)
print(f"\nSaved {PLOT_DIR / 'z_score_distribution.png'}")

# 4b. Same-country comparison (violin plot)
fig, ax = plt.subplots(figsize=(7, 5))
plot_df = df[["z_score", "same_country"]].copy()
plot_df["group"] = plot_df["same_country"].map({0: "Different country", 1: "Same country"})
sns.violinplot(data=plot_df, x="group", y="z_score", hue="group", ax=ax, inner="box",
               palette={"Different country": COLORS["other"], "Same country": COLORS["same"]},
               cut=0, legend=False)
ax.axhline(0, color="black", linestyle="--", linewidth=0.8, alpha=0.5)
ax.set_xlabel("")
ax.set_ylabel("z-score")
ax.set_title(f"Same-country vs different-country scoring\n"
             f"(diff = {observed_diff:+.3f}, p = {p_value:.3f})")
fig.tight_layout()
fig.savefig(PLOT_DIR / "same_country_comparison.png", dpi=150)
plt.close(fig)
print(f"Saved {PLOT_DIR / 'same_country_comparison.png'}")

# 4c. Per-country bias bar chart with bootstrap CIs
eligible = [r for r in per_country if r["n_same_country"] >= MIN_SAME_COUNTRY_OBS]

# Bootstrap 95% CI for each eligible country
for row in eligible:
    mask_same = (df["judge_country"] == row["country"]) & (df["same_country"] == 1)
    mask_other = (df["judge_country"] == row["country"]) & (df["same_country"] == 0)
    z_s = df.loc[mask_same, "z_score"].values
    z_o = df.loc[mask_other, "z_score"].values

    boot_diffs = np.empty(N_BOOTSTRAP)
    for b in range(N_BOOTSTRAP):
        bs = RNG.choice(z_s, size=len(z_s), replace=True)
        bo = RNG.choice(z_o, size=len(z_o), replace=True)
        boot_diffs[b] = bs.mean() - bo.mean()

    row["ci_lo"] = float(np.percentile(boot_diffs, 2.5))
    row["ci_hi"] = float(np.percentile(boot_diffs, 97.5))

# Sort by bias magnitude for plot
eligible.sort(key=lambda x: x["bias"])

fig, ax = plt.subplots(figsize=(8, max(4, len(eligible) * 0.5)))
countries = [r["country"] for r in eligible]
biases = [r["bias"] for r in eligible]
ci_lo = [r["ci_lo"] for r in eligible]
ci_hi = [r["ci_hi"] for r in eligible]
xerr_lo = [b - lo for b, lo in zip(biases, ci_lo)]
xerr_hi = [hi - b for b, hi in zip(biases, ci_hi)]

bar_colors = [COLORS["same"] if b > 0 else COLORS["other"] for b in biases]
ax.barh(countries, biases, color=bar_colors, alpha=0.8, edgecolor="white")
ax.errorbar(biases, countries, xerr=[xerr_lo, xerr_hi],
            fmt="none", ecolor="black", capsize=3, linewidth=1)
ax.axvline(0, color="black", linestyle="-", linewidth=0.8)
ax.set_xlabel("Bias estimate (mean z-score difference: same − other)")
ax.set_title(f"Per-country bias estimates (≥{MIN_SAME_COUNTRY_OBS} same-country obs)\n"
             f"with 95% bootstrap CI")

# Annotate with n
for i, row in enumerate(eligible):
    ax.annotate(f"n={row['n_same_country']}", xy=(max(biases) + 0.02, i),
                va="center", fontsize=8, color="gray")

fig.tight_layout()
fig.savefig(PLOT_DIR / "per_country_bias.png", dpi=150)
plt.close(fig)
print(f"Saved {PLOT_DIR / 'per_country_bias.png'}")

# 4d. FR→USA deviation plot
fig, ax = plt.subplots(figsize=(8, 5))
fr_mask = df["judge_country"] == "FRA"
bins = np.linspace(df.loc[fr_mask, "z_score"].min() - 0.1,
                   df.loc[fr_mask, "z_score"].max() + 0.1, 40)

ax.hist(z_fr_other, bins=bins, alpha=0.6, label=f"FR→other (n={len(z_fr_other)})",
        color=COLORS["other"], edgecolor="white")
ax.hist(z_fr_usa, bins=bins, alpha=0.7, label=f"FR→USA (n={len(z_fr_usa)})",
        color=COLORS["fr_usa"], edgecolor="white")
ax.axvline(mean_fr_other, color=COLORS["other"], linestyle="--", linewidth=1.5,
           label=f"FR→other mean ({mean_fr_other:+.3f})")
ax.axvline(mean_fr_usa, color=COLORS["fr_usa"], linestyle="--", linewidth=1.5,
           label=f"FR→USA mean ({mean_fr_usa:+.3f})")
ax.set_xlabel("z-score")
ax.set_ylabel("Count")
ax.set_title("French judges: scoring USA skaters vs others")
ax.legend(fontsize=9)
fig.tight_layout()
fig.savefig(PLOT_DIR / "fr_usa_deviation.png", dpi=150)
plt.close(fig)
print(f"Saved {PLOT_DIR / 'fr_usa_deviation.png'}")

# ---------------------------------------------------------------------------
# 5. JSON output
# ---------------------------------------------------------------------------

output = {
    "overall_same_country_bias": {
        "mean_same_country": float(mean_same),
        "mean_other_country": float(mean_other),
        "difference": float(observed_diff),
        "permutation_p_value": float(p_value),
        "n_same": int(len(z_same)),
        "n_other": int(len(z_other)),
        "n_permutations": N_PERMUTATIONS,
    },
    "fr_usa_bias": {
        "mean_fr_usa": float(mean_fr_usa),
        "mean_fr_other": float(mean_fr_other),
        "difference": float(mean_fr_usa - mean_fr_other),
        "n_fr_usa": int(len(z_fr_usa)),
        "n_fr_other": int(len(z_fr_other)),
    },
    "per_country_biases": per_country,
    "crosstab": crosstab_dict,
}

json_path = OUTPUT_DIR / "descriptive_bias.json"
json_path.write_text(json.dumps(output, indent=2))
print(f"\nSaved {json_path}")

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print(f"Overall same-country bias: {observed_diff:+.4f} SD (p = {p_value:.4f})")
if p_value < 0.05:
    print("  → Statistically significant at α=0.05")
else:
    print("  → Not statistically significant at α=0.05")
print(f"FR→USA mean z-score: {mean_fr_usa:+.4f} (vs FR→other: {mean_fr_other:+.4f})")

top_biased = [r for r in per_country if r["n_same_country"] >= MIN_SAME_COUNTRY_OBS]
top_biased.sort(key=lambda x: x["bias"], reverse=True)
if top_biased:
    print(f"\nMost biased countries (≥{MIN_SAME_COUNTRY_OBS} obs):")
    for r in top_biased[:5]:
        print(f"  {r['country']}: {r['bias']:+.4f} (n={r['n_same_country']})")
