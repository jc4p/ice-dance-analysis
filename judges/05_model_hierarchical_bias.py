"""Model 2: Hierarchical per-country bias + FR→USA rivalry."""

import argparse
import json
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm


def load_data():
    df = pd.read_parquet("data/pcs_observations.parquet")
    coords_data = json.load(open("data/coords.json"))
    return df, coords_data


def build_model(df, coords_data):
    n_jc = len(coords_data["judge_countries"])
    coords = {
        "judge_country": coords_data["judge_countries"],
        "obs": np.arange(len(df)),
    }

    with pm.Model(coords=coords) as model:
        jc_idx = pm.Data("judge_country_idx", df["judge_country_idx"].values, dims="obs")
        sc_flag = pm.Data("same_country", df["same_country"].values.astype(float), dims="obs")
        fr_usa = pm.Data("fr_judging_usa", df["fr_judging_usa"].values.astype(float), dims="obs")
        y = pm.Data("y_obs", df["z_score"].values, dims="obs")

        # Base model
        intercept = pm.Normal("intercept", mu=0, sigma=0.5)
        lam = pm.ZeroSumNormal("judge_severity", sigma=0.3, shape=n_jc, dims="judge_country")
        sigma = pm.HalfStudentT("sigma", nu=4, sigma=0.5)

        # Hierarchical same-country bias (non-centered)
        mu_bias = pm.Normal("mu_bias", mu=0, sigma=0.3)
        sigma_bias = pm.HalfNormal("sigma_bias", sigma=0.15)
        beta_raw = pm.Normal("beta_raw", mu=0, sigma=1, shape=n_jc, dims="judge_country")
        beta = pm.Deterministic("country_bias", mu_bias + sigma_bias * beta_raw, dims="judge_country")

        # FR→USA rivalry
        beta_fr_usa = pm.Normal("fr_underscoring_usa", mu=0, sigma=0.3)

        mu = intercept + lam[jc_idx] + beta[jc_idx] * sc_flag + beta_fr_usa * fr_usa
        pm.Normal("z_score", mu=mu, sigma=sigma, observed=y, dims="obs")

    return model


def print_diagnostics(idata):
    print("\n=== Convergence Diagnostics ===")

    divergences = int(idata.sample_stats["diverging"].sum())
    n_draws = int(idata.sample_stats["diverging"].size)
    print(f"Divergences: {divergences}/{n_draws} ({divergences/n_draws*100:.2f}%)")

    rhat = az.rhat(idata)
    rhat_max = max(float(rhat[v].max()) for v in rhat.data_vars)
    print(f"R-hat max: {rhat_max:.4f} {'⚠ > 1.01!' if rhat_max > 1.01 else '✓'}")

    ess = az.ess(idata)
    ess_bulk_min = min(float(ess[v].min()) for v in ess.data_vars)
    ess_tail = az.ess(idata, method="tail")
    ess_tail_min = min(float(ess_tail[v].min()) for v in ess_tail.data_vars)
    print(f"ESS bulk min: {ess_bulk_min:.0f} {'⚠ < 400!' if ess_bulk_min < 400 else '✓'}")
    print(f"ESS tail min: {ess_tail_min:.0f} {'⚠ < 400!' if ess_tail_min < 400 else '✓'}")

    if divergences > 0 or rhat_max > 1.01 or ess_bulk_min < 400:
        print("\n⚠ CONVERGENCE ISSUES DETECTED — interpret results with caution")
    else:
        print("\n✓ All diagnostics pass")


def print_results(idata, coords_data):
    print("\n=== Model 2 Results: Hierarchical Bias ===")

    # Hyperparameters
    mu_bias_samples = idata.posterior["mu_bias"].values.flatten()
    sigma_bias_samples = idata.posterior["sigma_bias"].values.flatten()

    mu_hdi = az.hdi(idata, var_names=["mu_bias"], hdi_prob=0.94)
    sigma_hdi = az.hdi(idata, var_names=["sigma_bias"], hdi_prob=0.94)

    print(f"\nμ_bias (overall national bias):")
    print(f"  Mean: {np.mean(mu_bias_samples):.4f}")
    print(f"  94% HDI: [{float(mu_hdi['mu_bias'].values[0]):.4f}, {float(mu_hdi['mu_bias'].values[1]):.4f}]")
    print(f"  P(μ_bias > 0): {float(np.mean(mu_bias_samples > 0)):.4f}")

    print(f"\nσ_bias (cross-country variation):")
    print(f"  Mean: {np.mean(sigma_bias_samples):.4f}")
    print(f"  94% HDI: [{float(sigma_hdi['sigma_bias'].values[0]):.4f}, {float(sigma_hdi['sigma_bias'].values[1]):.4f}]")

    # Country-level biases
    print("\nCountry-level bias (β) — sorted by mean:")
    summary = az.summary(idata, var_names=["country_bias"], hdi_prob=0.94)
    summary.index = coords_data["judge_countries"]
    summary_sorted = summary.sort_values("mean", ascending=False)

    print(f"\n{'Country':<8} {'Mean':>7} {'SD':>7} {'HDI 3%':>8} {'HDI 97%':>8} {'P(β>0)':>8}")
    print("-" * 52)
    for country, row in summary_sorted.iterrows():
        # Compute P(beta > 0) for this country
        beta_samples = idata.posterior["country_bias"].sel(judge_country=country).values.flatten()
        p_pos = float(np.mean(beta_samples > 0))
        print(f"{country:<8} {row['mean']:>7.3f} {row['sd']:>7.3f} {row['hdi_3%']:>8.3f} {row['hdi_97%']:>8.3f} {p_pos:>8.3f}")

    # FR→USA rivalry
    fr_usa_samples = idata.posterior["fr_underscoring_usa"].values.flatten()
    fr_usa_hdi = az.hdi(idata, var_names=["fr_underscoring_usa"], hdi_prob=0.94)
    print(f"\nβ_FR→USA (French judges scoring US skaters):")
    print(f"  Mean: {np.mean(fr_usa_samples):.4f}")
    print(f"  94% HDI: [{float(fr_usa_hdi['fr_underscoring_usa'].values[0]):.4f}, {float(fr_usa_hdi['fr_underscoring_usa'].values[1]):.4f}]")
    print(f"  P(β < 0): {float(np.mean(fr_usa_samples < 0)):.4f}")

    if float(fr_usa_hdi["fr_underscoring_usa"].values[1]) < 0:
        print("  → Evidence of FR underscoring USA")
    elif float(fr_usa_hdi["fr_underscoring_usa"].values[0]) > 0:
        print("  → Evidence of FR overscoring USA (unexpected)")
    else:
        print("  → HDI includes zero — inconclusive")

    # Global params
    print("\nGlobal parameters:")
    for var in ["intercept", "sigma"]:
        s = az.summary(idata, var_names=[var], hdi_prob=0.94)
        print(f"  {var}: mean={s['mean'].values[0]:.4f}, 94% HDI=[{s['hdi_3%'].values[0]:.4f}, {s['hdi_97%'].values[0]:.4f}]")


def main():
    parser = argparse.ArgumentParser(description="Model 2: Hierarchical per-country bias")
    parser.add_argument("--dry-run", action="store_true", help="Build model and print summary, don't sample")
    args = parser.parse_args()

    print("Loading data...")
    df, coords_data = load_data()
    print(f"  {len(df)} observations, {len(coords_data['judge_countries'])} judge countries")
    print(f"  {df['same_country'].sum()} same-country observations ({df['same_country'].mean()*100:.1f}%)")
    print(f"  {df['fr_judging_usa'].sum()} FR→USA observations")

    print("Building model...")
    model = build_model(df, coords_data)
    print(model.point_logps())

    if args.dry_run:
        print("\n[DRY RUN] Model summary:")
        print(model)
        return

    print("\nSampling...")
    try:
        with model:
            idata = pm.sample(
                draws=2000, tune=2000, chains=4,
                target_accept=0.95, random_seed=42,
                nuts_sampler="nutpie",
                idata_kwargs={"log_likelihood": True},
            )
    except Exception as e:
        print(f"nutpie failed ({e}), falling back to default sampler...")
        with model:
            idata = pm.sample(
                draws=2000, tune=2000, chains=4,
                target_accept=0.95, random_seed=42,
                idata_kwargs={"log_likelihood": True},
            )

    # Compute log-likelihood (nutpie ignores idata_kwargs)
    if not hasattr(idata, "log_likelihood"):
        print("Computing log-likelihood...")
        with model:
            pm.compute_log_likelihood(idata)

    print_diagnostics(idata)
    print_results(idata, coords_data)

    # Posterior predictive check
    print("\nRunning posterior predictive check...")
    with model:
        pm.sample_posterior_predictive(idata, extend_inferencedata=True)

    # Save
    Path("output").mkdir(exist_ok=True)
    idata.to_netcdf("output/model_2_idata.nc")
    print("\nSaved to output/model_2_idata.nc")


if __name__ == "__main__":
    main()
