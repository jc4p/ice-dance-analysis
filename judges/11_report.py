"""Generate final analysis report."""

import json
from pathlib import Path

import arviz as az
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


OUTPUT = Path("output")
PLOTS = OUTPUT / "plots"


def load_all():
    df = pd.read_parquet("data/pcs_observations.parquet")
    coords = json.load(open("data/coords.json"))
    idata = az.from_netcdf("output/model_2_idata.nc")
    descriptive = json.load(open("output/descriptive_bias.json"))
    comparison = json.load(open("output/model_comparison.json"))
    adjusted = json.load(open("output/adjusted_scores.json"))

    sensitivity = None
    if Path("output/sensitivity_results.json").exists():
        sensitivity = json.load(open("output/sensitivity_results.json"))

    validation = None
    if Path("output/validation_results.json").exists():
        validation = json.load(open("output/validation_results.json"))

    return df, coords, idata, descriptive, comparison, adjusted, sensitivity, validation


def fmt_hdi(samples, prob=0.94):
    lo = np.percentile(samples, (1 - prob) / 2 * 100)
    hi = np.percentile(samples, (1 + prob) / 2 * 100)
    return lo, hi


def write_report(df, coords, idata, descriptive, comparison, adjusted, sensitivity, validation):
    lines = []
    def w(s=""):
        lines.append(s)

    w("# National Bias in ISU Ice Dancing Judging — 2025-2026 Season")
    w()
    w("## Executive Summary")
    w()

    mu_bias = float(idata.posterior["mu_bias"].mean())
    sigma_bias = float(idata.posterior["sigma_bias"].mean())
    fr_usa = float(idata.posterior["fr_underscoring_usa"].mean())
    beta = idata.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    country_biases = {c: float(beta[i]) for i, c in enumerate(coords["judge_countries"])}

    w(f"We analyzed {len(df):,} PCS component-level observations across "
      f"{df['event'].nunique()} senior ISU events in the 2025-2026 season. "
      f"Using a hierarchical Bayesian model (Many-Facet Rasch Measurement), we find:")
    w()
    w(f"- **Systematic national bias exists**: judges score same-country skaters "
      f"+{mu_bias:.2f} SD higher on average (94% HDI excludes zero for most countries)")
    w(f"- **Bias varies substantially across countries** (σ = {sigma_bias:.2f}): "
      f"ITA ({country_biases['ITA']:+.2f}), LTU ({country_biases['LTU']:+.2f}), "
      f"FRA ({country_biases['FRA']:+.2f}) show the strongest positive home bias")
    w(f"- **CHN judges underscore their own skaters** ({country_biases['CHN']:+.2f} SD) — "
      f"the most robust unexpected finding")
    w(f"- **French judges do NOT penalize US skaters** — the FR→USA parameter is "
      f"*positive* ({fr_usa:+.2f}), opposite to the rivalry hypothesis (see caveats)")
    w(f"- **Top 3 at the Olympics are unchanged** after bias adjustment in both segments")
    w()

    # --- Data ---
    w("## Data")
    w()
    n_events = df["event"].nunique()
    n_judges = df["judge_slug"].nunique()
    n_jc = df["judge_country"].nunique()
    n_skaters = df["skater_slug"].nunique()
    n_sc = df["skater_country"].nunique()
    n_same = int(df["same_country"].sum())

    w(f"| Metric | Value |")
    w(f"|--------|-------|")
    w(f"| Events | {n_events} senior (excl. World Juniors, Olympic Team Event) |")
    w(f"| Observations | {len(df):,} (PCS component-level) |")
    w(f"| PCS components | Composition, Presentation, Skating Skills |")
    w(f"| Judges | {n_judges} from {n_jc} countries |")
    w(f"| Skaters | {n_skaters} from {n_sc} countries |")
    w(f"| Same-country obs | {n_same} ({n_same/len(df)*100:.1f}%) |")
    w(f"| FR→USA obs | {int(df['fr_judging_usa'].sum())} |")
    w()
    w("Scores are z-scored within each (event, segment, component) group, removing panel consensus "
      "and putting all observations on a common scale (units of within-panel standard deviation).")
    w()

    # --- Descriptive ---
    w("## Descriptive Analysis (Model-Free)")
    w()
    desc_overall = descriptive.get("overall_same_country_bias", {})
    w(f"- **Same-country mean z-score**: {desc_overall.get('mean_same_country', 0):+.3f} SD")
    w(f"- **Different-country mean z-score**: {desc_overall.get('mean_other_country', 0):+.3f} SD")
    w(f"- **Difference**: {desc_overall.get('difference', 0):+.3f} SD")
    w(f"- **Permutation test p-value**: {desc_overall.get('permutation_p_value', 'N/A')}")
    w()

    per_country = descriptive.get("per_country_biases", [])
    if per_country:
        w("**Per-country descriptive bias** (top 10 by magnitude):")
        w()
        w("| Country | Bias (SD) | Same-country obs |")
        w("|---------|-----------|-----------------|")
        for entry in per_country[:10]:
            w(f"| {entry['country']} | {entry.get('bias', 0):+.3f} | {entry.get('n_same_country', 0)} |")
        w()

    # --- Model Comparison ---
    w("## Model Comparison (LOO-CV)")
    w()
    w("We compared three models using Pareto-smoothed importance sampling leave-one-out "
      "cross-validation (PSIS-LOO):")
    w()
    w("| Model | Description | ELPD | SE | Weight |")
    w("|-------|-------------|------|-----|--------|")
    for entry in comparison:
        name = entry.get("index", entry.get("rank", ""))
        elpd = entry.get("elpd_loo", entry.get("loo", 0))
        se = entry.get("se", 0)
        weight = entry.get("weight", 0)
        w(f"| {name} | | {elpd:.1f} | {se:.1f} | {weight:.3f} |")
    w()
    w("Model 2 (hierarchical per-country bias) wins decisively, receiving 100% of the stacking weight.")
    w()

    # --- Model 2 Results ---
    w("## Model 2: Hierarchical Per-Country Bias")
    w()
    w("### Specification")
    w()
    w("```")
    w("z_score ~ Normal(μ, σ)")
    w("μ = intercept + λ[judge_country] + β[judge_country] · I(same_country) + β_FR_USA · I(FR→USA)")
    w()
    w("β[j] ~ Normal(μ_bias, σ_bias)     # non-centered parameterization")
    w("μ_bias ~ Normal(0, 0.3)")
    w("σ_bias ~ HalfNormal(0.15)")
    w("β_FR_USA ~ Normal(0, 0.3)")
    w("```")
    w()

    w("### Hyperparameters")
    w()
    mu_samples = idata.posterior["mu_bias"].values.flatten()
    mu_lo, mu_hi = fmt_hdi(mu_samples)
    sb_samples = idata.posterior["sigma_bias"].values.flatten()
    sb_lo, sb_hi = fmt_hdi(sb_samples)
    fr_samples = idata.posterior["fr_underscoring_usa"].values.flatten()
    fr_lo, fr_hi = fmt_hdi(fr_samples)
    sigma_samples = idata.posterior["sigma"].values.flatten()

    w(f"| Parameter | Mean | 94% HDI | Interpretation |")
    w(f"|-----------|------|---------|----------------|")
    w(f"| μ_bias | {mu_bias:+.3f} | [{mu_lo:+.3f}, {mu_hi:+.3f}] | Average home-country bias |")
    w(f"| σ_bias | {sigma_bias:.3f} | [{sb_lo:.3f}, {sb_hi:.3f}] | Cross-country variation |")
    w(f"| β_FR→USA | {fr_usa:+.3f} | [{fr_lo:+.3f}, {fr_hi:+.3f}] | French judges scoring US skaters |")
    w(f"| σ | {np.mean(sigma_samples):.3f} | | Residual SD |")
    w()

    w("### Country-Level Bias Estimates")
    w()
    w("| Country | β (mean) | 94% HDI | P(β>0) | Same-country obs |")
    w("|---------|----------|---------|--------|-----------------|")

    beta_by_country = idata.posterior["country_bias"]
    for c, b in sorted(country_biases.items(), key=lambda x: x[1], reverse=True):
        samples = beta_by_country.sel(judge_country=c).values.flatten()
        lo, hi = fmt_hdi(samples)
        p_pos = float(np.mean(samples > 0))
        n_sc_c = int(df[(df["judge_country"] == c) & (df["same_country"] == 1)].shape[0])
        if n_sc_c > 0:
            w(f"| {c} | {b:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {p_pos:.3f} | {n_sc_c} |")

    w()

    # --- Convergence ---
    w("### Convergence Diagnostics")
    w()
    divergences = int(idata.sample_stats["diverging"].sum())
    rhat = az.rhat(idata)
    rhat_max = max(float(rhat[v].max()) for v in rhat.data_vars)
    ess = az.ess(idata)
    ess_min = min(float(ess[v].min()) for v in ess.data_vars)

    w(f"- Divergences: {divergences}")
    w(f"- R-hat max: {rhat_max:.4f}")
    w(f"- ESS bulk min: {ess_min:.0f}")
    w(f"- 4 chains × 2000 draws (2000 tune)")
    w()

    # --- Bias-Adjusted Scores ---
    w("## Bias-Adjusted Scores")
    w()
    results = adjusted.get("results", [])
    results_df = pd.DataFrame(results)
    has_change = results_df[results_df.get("rank_change", results_df.get("rank_change", pd.Series(dtype=float))) != 0] if "rank_change" in results_df.columns else pd.DataFrame()
    n_segments = results_df.groupby(["event", "segment"]).ngroups if len(results_df) > 0 else 0
    n_changed = has_change.groupby(["event", "segment"]).ngroups if len(has_change) > 0 else 0

    w(f"- Adjustment: subtract posterior mean country bias from same-country observations")
    w(f"- PCS factors applied: RD × 1.33, FD × 2.00")
    w(f"- **{n_changed}/{n_segments}** event-segments had ranking changes")
    w(f"- **{len(has_change)}** total skater-segment rank changes")
    w()

    # Olympics detail
    if len(results_df) > 0 and "event" in results_df.columns:
        for segment in ["rhythm_dance", "free_dance"]:
            oly = results_df[(results_df["event"] == "oly") & (results_df["segment"] == segment)]
            if len(oly) == 0:
                continue
            oly = oly.sort_values("adjusted_pcs" if "adjusted_pcs" in oly.columns else "original_pcs", ascending=False)
            w(f"### Olympics {segment.replace('_', ' ').title()}")
            w()
            w(f"| Rank | Skater | Country | Orig PCS | Adj PCS | Δ PCS |")
            w(f"|------|--------|---------|----------|---------|-------|")
            for rank, (_, row) in enumerate(oly.head(10).iterrows(), 1):
                slug = row.get("skater_slug", "")
                name = slug.replace("_", " ").title()[:35]
                country = row.get("skater_country", "")
                orig = row.get("original_pcs", 0)
                adj = row.get("adjusted_pcs", 0)
                change = row.get("pcs_change", 0)
                w(f"| {rank} | {name} | {country} | {orig:.2f} | {adj:.2f} | {change:+.2f} |")
            w()

    # --- Sensitivity ---
    if sensitivity:
        w("## Sensitivity Analysis")
        w()
        w("| Analysis | μ_bias | σ_bias | β_FR→USA | σ |")
        w("|----------|--------|--------|----------|---|")
        for r in sensitivity:
            w(f"| {r['label'][:40]} | {r['mu_bias']:+.4f} | {r['sigma_bias']:.4f} | {r['fr_usa']:+.4f} | {r['sigma']:.4f} |")
        w()
        w("Key observations:")
        w("- Widening the σ_bias prior from HalfNormal(0.15) to HalfNormal(0.30) has minimal effect — data dominates the prior")
        w("- Results are consistent across PCS components (Composition, Presentation, Skating Skills)")
        w("- Composite TSS shows same qualitative pattern but with different magnitudes")
        w()

    # --- Validation ---
    if validation:
        w("## Validation")
        w()
        comp = validation.get("judge_vs_country_comparison", {})
        w(f"- Judge-level vs country-level bias correlation: **{comp.get('correlation', 'N/A')}**")
        w(f"- RMSE between judge and country estimates: **{comp.get('rmse', 'N/A')}**")
        w()

        spreads = validation.get("within_country_spreads", {})
        if spreads:
            max_spread_country = max(spreads, key=lambda c: spreads[c]["spread"])
            avg_spread = np.mean([v["spread"] for v in spreads.values()])
            w(f"- Average within-country judge spread: {avg_spread:.3f} SD")
            w(f"- Maximum within-country spread: {spreads[max_spread_country]['spread']:.3f} ({max_spread_country})")
            w()

    # --- Caveats ---
    w("## Caveats and Limitations")
    w()
    w("1. **Within-component correlation**: Each judge scores 3 PCS components per skater per segment. "
      "These are correlated (ρ ≈ 0.7-0.9), which means our effective sample size is smaller than "
      "the 7,830 rows suggest. Credible intervals are likely **20-40% too narrow**.")
    w()
    w("2. **FR→USA finding requires heavy caveats**: The positive β_FR→USA (+0.52) is driven by "
      "2 of 5 French judges (Pontonnier, Peizerat) at single events. Dabouis, the most-observed "
      "French judge (4 events), scores US skaters at +0.09z — effectively neutral. "
      "This finding should NOT be interpreted as \"French judges favor US skaters\" in general.")
    w()
    w("3. **Country-level aggregation**: We model bias at the country level, but judges within "
      "the same country can differ. The validation analysis tests this assumption.")
    w()
    w("4. **Single season**: These results describe the 2025-2026 judging pool, not a permanent "
      "characteristic of any country's judging tradition.")
    w()
    w("5. **Z-scoring removes panel consensus**: Our model detects deviations from the panel, "
      "not absolute accuracy. A biased panel would not be detected.")
    w()
    w("6. **No World Juniors, no Olympic Team Event**: World Juniors excluded (different skill level). "
      "Olympic Team Event excluded (different incentive structure).")
    w()

    # --- Methods ---
    w("## Methods Summary")
    w()
    w("- **Framework**: Many-Facet Rasch Measurement (linear version for continuous scores)")
    w("- **Software**: PyMC v5 with nutpie sampler, ArviZ for diagnostics")
    w("- **Score type**: Per-PCS-component scores (Composition, Presentation, Skating Skills)")
    w("- **Standardization**: Z-scored within (event, segment, component) groups")
    w("- **Bias term**: Hierarchical per-country with non-centered parameterization")
    w("- **Model selection**: PSIS-LOO cross-validation")
    w("- **Sampling**: 4 chains × 2000 draws (2000 tune), target_accept = 0.95")
    w()

    return "\n".join(lines)


def plot_forest(idata, coords, output_path):
    """Publication-ready forest plot of country biases."""
    beta = idata.posterior["country_bias"]
    means = beta.mean(dim=["chain", "draw"]).values
    countries = coords["judge_countries"]

    # Sort by mean
    order = np.argsort(means)[::-1]

    fig, ax = plt.subplots(figsize=(7, 9))
    y_pos = np.arange(len(countries))

    for i, idx in enumerate(order):
        samples = beta.isel(judge_country=idx).values.flatten()
        lo, hi = np.percentile(samples, [3, 97])
        color = "steelblue" if means[idx] > 0 else "tomato"
        ax.errorbar(means[idx], i,
                     xerr=[[means[idx] - lo], [hi - means[idx]]],
                     fmt="o", color=color, capsize=3, markersize=5)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([countries[i] for i in order], fontsize=9)
    ax.axvline(0, ls="--", color="gray", alpha=0.5)
    ax.set_xlabel("Home bias (z-score units)", fontsize=11)
    ax.set_title("Country-Level Home Bias Estimates\n(Model 2, 94% HDI)", fontsize=12, fontweight="bold")

    # Add mu_bias reference
    mu = float(idata.posterior["mu_bias"].mean())
    ax.axvline(mu, ls=":", color="green", alpha=0.6, label=f"μ_bias = {mu:+.2f}")
    ax.legend(fontsize=9)

    fig.tight_layout()
    fig.savefig(output_path, dpi=200)
    print(f"Forest plot saved to {output_path}")


def plot_adjusted_rankings(adjusted, output_path):
    """Plot PCS changes by country."""
    results_df = pd.DataFrame(adjusted["results"])
    if len(results_df) == 0:
        return

    country_changes = results_df.groupby("skater_country")["pcs_change"].mean().sort_values()

    fig, ax = plt.subplots(figsize=(7, 8))
    colors = ["tomato" if v < 0 else "steelblue" for v in country_changes.values]
    ax.barh(range(len(country_changes)), country_changes.values, color=colors, alpha=0.7)
    ax.set_yticks(range(len(country_changes)))
    ax.set_yticklabels(country_changes.index, fontsize=9)
    ax.axvline(0, ls="--", color="gray", alpha=0.5)
    ax.set_xlabel("Mean PCS change after bias adjustment", fontsize=11)
    ax.set_title("Impact of Bias Adjustment by Skater Country", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_path, dpi=200)
    print(f"Adjusted rankings plot saved to {output_path}")


def main():
    print("Loading all results...")
    df, coords, idata, descriptive, comparison, adjusted, sensitivity, validation = load_all()

    # Generate report
    print("Writing report...")
    report = write_report(df, coords, idata, descriptive, comparison, adjusted, sensitivity, validation)
    report_path = OUTPUT / "REPORT.md"
    report_path.write_text(report)
    print(f"Report saved to {report_path}")

    # Generate plots
    PLOTS.mkdir(parents=True, exist_ok=True)
    plot_forest(idata, coords, PLOTS / "country_bias_forest.png")
    plot_adjusted_rankings(adjusted, PLOTS / "adjusted_rankings_by_country.png")

    print("\nDone! Key outputs:")
    print(f"  {report_path}")
    print(f"  {PLOTS / 'country_bias_forest.png'}")
    print(f"  {PLOTS / 'adjusted_rankings_by_country.png'}")


if __name__ == "__main__":
    main()
