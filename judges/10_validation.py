"""Validation: within-country judge consistency and judge-level model."""

import json
from pathlib import Path

import arviz as az
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pymc as pm


def load_data():
    df = pd.read_parquet("data/pcs_observations.parquet")
    coords_data = json.load(open("data/coords.json"))
    idata = az.from_netcdf("output/model_2_idata.nc")
    return df, coords_data, idata


def residual_consistency(df, idata, coords_data):
    """Check if judges within the same country show consistent bias patterns.

    Approach: compute per-judge same-country mean deviation (raw z-score),
    then check within-country spread. If one French judge is +1.5 and another
    is -0.2, the country-level model is masking important variation.
    """
    print("\n" + "=" * 60)
    print("VALIDATION A: Within-Country Judge Consistency")
    print("=" * 60)

    # Per-judge same-country mean z-score
    sc = df[df["same_country"] == 1].copy()
    judge_stats = (
        sc.groupby(["judge_slug", "judge_country"])
        .agg(
            mean_z=("z_score", "mean"),
            n_obs=("z_score", "count"),
            std_z=("z_score", "std"),
        )
        .reset_index()
    )

    # Country-level bias from Model 2 posterior
    beta_mean = idata.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    country_bias = {c: float(beta_mean[i]) for i, c in enumerate(coords_data["judge_countries"])}
    judge_stats["country_model_bias"] = judge_stats["judge_country"].map(country_bias)
    judge_stats["residual"] = judge_stats["mean_z"] - judge_stats["country_model_bias"]

    # Focus on countries with 2+ judges having same-country obs
    country_judge_counts = judge_stats.groupby("judge_country").size()
    multi_judge_countries = country_judge_counts[country_judge_counts >= 2].index.tolist()

    print(f"\nCountries with 2+ judges having same-country observations: {len(multi_judge_countries)}")
    print(f"\n{'Country':<6} {'Model β':>8} {'Judge':<30} {'n':>4} {'Mean z':>7} {'Residual':>9}")
    print("-" * 72)

    within_country_spreads = {}
    for country in sorted(multi_judge_countries):
        judges = judge_stats[judge_stats["judge_country"] == country].sort_values("mean_z", ascending=False)
        model_b = country_bias[country]
        spread = judges["mean_z"].max() - judges["mean_z"].min()
        within_country_spreads[country] = {
            "spread": round(float(spread), 4),
            "n_judges": len(judges),
            "model_bias": round(model_b, 4),
        }

        for i, (_, row) in enumerate(judges.iterrows()):
            country_label = country if i == 0 else ""
            model_label = f"{model_b:+.3f}" if i == 0 else ""
            print(
                f"{country_label:<6} {model_label:>8} "
                f"{row['judge_slug'][:28]:<30} {int(row['n_obs']):>4} "
                f"{row['mean_z']:>+7.3f} {row['residual']:>+9.3f}"
            )

    # Overall check: is within-country spread small relative to between-country spread?
    between_spread = max(country_bias.values()) - min(country_bias.values())
    avg_within_spread = np.mean([v["spread"] for v in within_country_spreads.values()])
    max_within_spread = max(v["spread"] for v in within_country_spreads.values())
    max_within_country = max(within_country_spreads, key=lambda c: within_country_spreads[c]["spread"])

    print(f"\n--- Summary ---")
    print(f"  Between-country bias range (model): {between_spread:.3f}")
    print(f"  Average within-country spread:      {avg_within_spread:.3f}")
    print(f"  Max within-country spread:          {max_within_spread:.3f} ({max_within_country})")
    print(f"  Ratio (avg within / between):       {avg_within_spread / between_spread:.2f}")

    if avg_within_spread / between_spread < 0.5:
        print("  → Country-level aggregation appears justified (within < between)")
    else:
        print("  → ⚠ Substantial within-country variation — country-level model may be too coarse")

    return within_country_spreads


def judge_level_model(df, coords_data):
    """Fit a judge-level (not country-level) bias model on judges with 6+ same-country obs.

    Compare judge-level estimates with country-level estimates from Model 2.
    """
    print("\n" + "=" * 60)
    print("VALIDATION B: Judge-Level Bias Model")
    print("=" * 60)

    # Identify judges with enough same-country observations
    sc_counts = df[df["same_country"] == 1].groupby("judge_slug").size()
    eligible_judges = sc_counts[sc_counts >= 6].index.tolist()
    print(f"\nJudges with 6+ same-country PCS obs: {len(eligible_judges)}")

    # Build judge-level index
    judge_slugs = sorted(eligible_judges)
    judge_map = {s: i for i, s in enumerate(judge_slugs)}

    # Filter data to events where these judges participated (all obs, not just same-country)
    df_sub = df[df["judge_slug"].isin(eligible_judges)].copy()
    df_sub["judge_idx"] = df_sub["judge_slug"].map(judge_map)

    # Also need judge_country_idx for severity
    n_jc = len(coords_data["judge_countries"])
    n_judges = len(judge_slugs)

    print(f"  {len(df_sub)} total observations from {n_judges} judges")
    print(f"  {df_sub['same_country'].sum()} same-country observations")

    coords = {
        "judge_country": coords_data["judge_countries"],
        "judge": judge_slugs,
        "obs": np.arange(len(df_sub)),
    }

    with pm.Model(coords=coords) as model:
        jc_idx = pm.Data("jc_idx", df_sub["judge_country_idx"].values, dims="obs")
        j_idx = pm.Data("j_idx", df_sub["judge_idx"].values, dims="obs")
        sc_flag = pm.Data("sc", df_sub["same_country"].values.astype(float), dims="obs")
        y = pm.Data("y", df_sub["z_score"].values, dims="obs")

        intercept = pm.Normal("intercept", 0, 0.5)
        lam = pm.ZeroSumNormal("judge_severity", sigma=0.3, shape=n_jc, dims="judge_country")
        sigma = pm.HalfStudentT("sigma", nu=4, sigma=0.5)

        # Judge-level bias (hierarchical)
        mu_j_bias = pm.Normal("mu_judge_bias", 0, 0.3)
        sigma_j_bias = pm.HalfNormal("sigma_judge_bias", 0.5)
        bias_raw = pm.Normal("bias_raw", 0, 1, shape=n_judges, dims="judge")
        judge_bias = pm.Deterministic("judge_bias", mu_j_bias + sigma_j_bias * bias_raw, dims="judge")

        mu = intercept + lam[jc_idx] + judge_bias[j_idx] * sc_flag
        pm.Normal("z_score", mu=mu, sigma=sigma, observed=y, dims="obs")

    print("\nSampling judge-level model...")
    try:
        with model:
            idata_j = pm.sample(
                draws=2000, tune=2000, chains=4,
                target_accept=0.95, random_seed=42,
                nuts_sampler="nutpie",
            )
    except Exception as e:
        print(f"nutpie failed ({e}), falling back...")
        with model:
            idata_j = pm.sample(
                draws=2000, tune=2000, chains=4,
                target_accept=0.95, random_seed=42,
            )

    # Diagnostics
    divergences = int(idata_j.sample_stats["diverging"].sum())
    rhat = az.rhat(idata_j)
    rhat_max = max(float(rhat[v].max()) for v in rhat.data_vars)
    print(f"\n  Divergences: {divergences}")
    print(f"  R-hat max: {rhat_max:.4f}")

    # Results
    mu_j = float(idata_j.posterior["mu_judge_bias"].mean())
    sigma_j = float(idata_j.posterior["sigma_judge_bias"].mean())
    print(f"\n  μ_judge_bias: {mu_j:+.4f}")
    print(f"  σ_judge_bias: {sigma_j:.4f}")

    # Per-judge estimates
    bias_mean = idata_j.posterior["judge_bias"].mean(dim=["chain", "draw"]).values
    bias_hdi = az.hdi(idata_j, var_names=["judge_bias"], hdi_prob=0.94)["judge_bias"].values

    judge_results = []
    print(f"\n{'Judge':<30} {'Country':>7} {'Bias':>7} {'HDI lo':>8} {'HDI hi':>8} {'SC obs':>7}")
    print("-" * 72)
    for i, slug in enumerate(judge_slugs):
        country = df_sub[df_sub["judge_slug"] == slug]["judge_country"].iloc[0]
        n_sc = int(df_sub[(df_sub["judge_slug"] == slug) & (df_sub["same_country"] == 1)].shape[0])
        print(
            f"{slug[:28]:<30} {country:>7} {bias_mean[i]:>+7.3f} "
            f"{bias_hdi[i, 0]:>+8.3f} {bias_hdi[i, 1]:>+8.3f} {n_sc:>7}"
        )
        judge_results.append({
            "judge_slug": slug,
            "judge_country": country,
            "bias_mean": round(float(bias_mean[i]), 4),
            "bias_hdi_lo": round(float(bias_hdi[i, 0]), 4),
            "bias_hdi_hi": round(float(bias_hdi[i, 1]), 4),
            "n_same_country_obs": n_sc,
        })

    return judge_results, judge_slugs, bias_mean, bias_hdi, idata_j


def compare_judge_vs_country(judge_results, idata_country, coords_data):
    """Compare judge-level and country-level estimates for the same countries."""
    print("\n" + "=" * 60)
    print("VALIDATION C: Judge-Level vs Country-Level Comparison")
    print("=" * 60)

    beta_country = idata_country.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    country_map = {c: float(beta_country[i]) for i, c in enumerate(coords_data["judge_countries"])}

    print(f"\n{'Judge':<30} {'Country':>7} {'Judge β':>8} {'Country β':>10} {'Diff':>7}")
    print("-" * 66)
    diffs = []
    for jr in judge_results:
        c_bias = country_map.get(jr["judge_country"], 0)
        diff = jr["bias_mean"] - c_bias
        diffs.append(diff)
        print(
            f"{jr['judge_slug'][:28]:<30} {jr['judge_country']:>7} "
            f"{jr['bias_mean']:>+8.3f} {c_bias:>+10.3f} {diff:>+7.3f}"
        )

    rmse = np.sqrt(np.mean(np.array(diffs) ** 2))
    corr = np.corrcoef(
        [jr["bias_mean"] for jr in judge_results],
        [country_map[jr["judge_country"]] for jr in judge_results]
    )[0, 1]

    print(f"\n  RMSE (judge vs country):   {rmse:.3f}")
    print(f"  Correlation:               {corr:.3f}")

    if corr > 0.5:
        print("  → Moderate-to-strong agreement: country-level model captures judge-level patterns")
    elif corr > 0.2:
        print("  → Weak agreement: country-level model is a rough approximation")
    else:
        print("  → ⚠ Poor agreement: judge-level variation dominates country-level patterns")

    return {"rmse": round(rmse, 4), "correlation": round(corr, 4)}


def plot_validation(judge_results, idata_country, coords_data, output_path):
    """Plot judge-level vs country-level bias comparison."""
    beta_country = idata_country.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    country_map = {c: float(beta_country[i]) for i, c in enumerate(coords_data["judge_countries"])}

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Panel 1: Judge-level estimates with country-level reference
    ax = axes[0]
    judge_biases = [jr["bias_mean"] for jr in judge_results]
    judge_lo = [jr["bias_hdi_lo"] for jr in judge_results]
    judge_hi = [jr["bias_hdi_hi"] for jr in judge_results]
    labels = [f"{jr['judge_slug'][:20]} ({jr['judge_country']})" for jr in judge_results]

    sorted_idx = np.argsort(judge_biases)[::-1]
    y_pos = np.arange(len(judge_results))

    for i, idx in enumerate(sorted_idx):
        jr = judge_results[idx]
        c_bias = country_map[jr["judge_country"]]
        ax.errorbar(jr["bias_mean"], i,
                     xerr=[[jr["bias_mean"] - jr["bias_hdi_lo"]], [jr["bias_hdi_hi"] - jr["bias_mean"]]],
                     fmt="o", color="steelblue", capsize=3, markersize=5)
        ax.plot(c_bias, i, "s", color="tomato", markersize=6, alpha=0.7)

    ax.set_yticks(y_pos)
    ax.set_yticklabels([labels[i] for i in sorted_idx], fontsize=7)
    ax.axvline(0, ls="--", color="gray", alpha=0.5)
    ax.set_xlabel("Home bias (z-score)")
    ax.set_title("Judge-level (blue) vs Country-level (red)")
    ax.legend(["Country model", "Judge model"], fontsize=8, loc="lower right")

    # Panel 2: Scatter of judge vs country
    ax = axes[1]
    j_vals = [jr["bias_mean"] for jr in judge_results]
    c_vals = [country_map[jr["judge_country"]] for jr in judge_results]
    ax.scatter(c_vals, j_vals, c="steelblue", s=40, alpha=0.7)
    for jr in judge_results:
        ax.annotate(jr["judge_slug"][:12], (country_map[jr["judge_country"]], jr["bias_mean"]),
                    fontsize=6, alpha=0.7)

    lims = [min(min(j_vals), min(c_vals)) - 0.2, max(max(j_vals), max(c_vals)) + 0.2]
    ax.plot(lims, lims, "--", color="gray", alpha=0.5)
    ax.set_xlabel("Country-level bias (Model 2)")
    ax.set_ylabel("Judge-level bias")
    ax.set_title("Judge vs Country Bias Estimates")
    ax.set_xlim(lims)
    ax.set_ylim(lims)
    ax.set_aspect("equal")

    fig.suptitle("Validation: Judge-Level vs Country-Level Bias", fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    print(f"\nPlot saved to {output_path}")


def main():
    print("Loading data and Model 2 posterior...")
    df, coords_data, idata_country = load_data()
    print(f"  {len(df)} observations")

    # A: Within-country consistency
    within_spreads = residual_consistency(df, idata_country, coords_data)

    # B: Judge-level model
    judge_results, judge_slugs, bias_mean, bias_hdi, idata_j = judge_level_model(df, coords_data)

    # C: Compare judge vs country
    comparison = compare_judge_vs_country(judge_results, idata_country, coords_data)

    # Plot
    Path("output/plots").mkdir(parents=True, exist_ok=True)
    plot_validation(judge_results, idata_country, coords_data, "output/plots/validation_judge_vs_country.png")

    # Save
    output = {
        "within_country_spreads": within_spreads,
        "judge_level_results": judge_results,
        "judge_vs_country_comparison": comparison,
    }
    with open("output/validation_results.json", "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to output/validation_results.json")


if __name__ == "__main__":
    main()
