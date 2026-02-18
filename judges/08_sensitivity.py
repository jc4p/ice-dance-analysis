"""Sensitivity analyses for Model 2."""

import json
from pathlib import Path

import arviz as az
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pymc as pm


def load_data(dataset="pcs"):
    if dataset == "pcs":
        df = pd.read_parquet("data/pcs_observations.parquet")
    else:
        df = pd.read_parquet("data/tss_observations.parquet")
    coords_data = json.load(open("data/coords.json"))
    return df, coords_data


def build_model(df, coords_data, sigma_bias_prior=0.15, label=""):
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

        intercept = pm.Normal("intercept", mu=0, sigma=0.5)
        lam = pm.ZeroSumNormal("judge_severity", sigma=0.3, shape=n_jc, dims="judge_country")
        sigma = pm.HalfStudentT("sigma", nu=4, sigma=0.5)

        mu_bias = pm.Normal("mu_bias", mu=0, sigma=0.3)
        sigma_bias = pm.HalfNormal("sigma_bias", sigma=sigma_bias_prior)
        beta_raw = pm.Normal("beta_raw", mu=0, sigma=1, shape=n_jc, dims="judge_country")
        beta = pm.Deterministic("country_bias", mu_bias + sigma_bias * beta_raw, dims="judge_country")

        beta_fr_usa = pm.Normal("fr_underscoring_usa", mu=0, sigma=0.3)

        mu = intercept + lam[jc_idx] + beta[jc_idx] * sc_flag + beta_fr_usa * fr_usa
        pm.Normal("z_score", mu=mu, sigma=sigma, observed=y, dims="obs")

    return model


def sample_model(model, label=""):
    print(f"\n{'='*60}")
    print(f"Sampling: {label}")
    print(f"{'='*60}")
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

    if not hasattr(idata, "log_likelihood"):
        print("Computing log-likelihood...")
        with model:
            pm.compute_log_likelihood(idata)

    return idata


def extract_summary(idata, coords_data, label=""):
    mu_bias = float(idata.posterior["mu_bias"].mean())
    sigma_bias = float(idata.posterior["sigma_bias"].mean())
    fr_usa = float(idata.posterior["fr_underscoring_usa"].mean())
    sigma = float(idata.posterior["sigma"].mean())

    beta_mean = idata.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    country_biases = {
        c: round(float(beta_mean[i]), 4)
        for i, c in enumerate(coords_data["judge_countries"])
    }

    mu_hdi = az.hdi(idata, var_names=["mu_bias"], hdi_prob=0.94)
    fr_hdi = az.hdi(idata, var_names=["fr_underscoring_usa"], hdi_prob=0.94)

    divergences = int(idata.sample_stats["diverging"].sum())
    rhat = az.rhat(idata)
    rhat_max = max(float(rhat[v].max()) for v in rhat.data_vars)

    result = {
        "label": label,
        "mu_bias": round(mu_bias, 4),
        "mu_bias_hdi": [round(float(mu_hdi["mu_bias"].values[i]), 4) for i in range(2)],
        "sigma_bias": round(sigma_bias, 4),
        "fr_usa": round(fr_usa, 4),
        "fr_usa_hdi": [round(float(fr_hdi["fr_underscoring_usa"].values[i]), 4) for i in range(2)],
        "sigma": round(sigma, 4),
        "divergences": divergences,
        "rhat_max": round(rhat_max, 4),
        "country_biases": country_biases,
    }

    print(f"\n--- {label} ---")
    print(f"  μ_bias:  {mu_bias:+.4f} HDI [{result['mu_bias_hdi'][0]:+.4f}, {result['mu_bias_hdi'][1]:+.4f}]")
    print(f"  σ_bias:  {sigma_bias:.4f}")
    print(f"  FR→USA:  {fr_usa:+.4f} HDI [{result['fr_usa_hdi'][0]:+.4f}, {result['fr_usa_hdi'][1]:+.4f}]")
    print(f"  σ:       {sigma:.4f}")
    print(f"  Diverg:  {divergences}  R-hat max: {rhat_max:.4f}")

    # Top/bottom biases
    sorted_b = sorted(country_biases.items(), key=lambda x: x[1], reverse=True)
    print(f"  Top 5:   {', '.join(f'{c} {v:+.3f}' for c, v in sorted_b[:5])}")
    print(f"  Bottom 3: {', '.join(f'{c} {v:+.3f}' for c, v in sorted_b[-3:])}")

    return result


def run_prior_sensitivity(coords_data):
    """Compare σ_bias priors: 0.15 (original) vs 0.30 (wider)."""
    df, _ = load_data("pcs")
    results = []

    for sigma_prior in [0.15, 0.30]:
        label = f"σ_bias prior = HalfNormal({sigma_prior})"
        model = build_model(df, coords_data, sigma_bias_prior=sigma_prior, label=label)
        idata = sample_model(model, label=label)
        summary = extract_summary(idata, coords_data, label=label)
        results.append(summary)

    return results


def run_tss_comparison(coords_data):
    """Run Model 2 on composite TSS scores instead of PCS components."""
    df_tss, _ = load_data("tss")
    label = "Composite TSS scores"
    print(f"\n  TSS dataset: {len(df_tss)} observations, {df_tss['same_country'].sum()} same-country")
    model = build_model(df_tss, coords_data, label=label)
    idata = sample_model(model, label=label)
    return extract_summary(idata, coords_data, label=label)


def run_per_component(coords_data):
    """Run Model 2 separately for each PCS component."""
    df_pcs, _ = load_data("pcs")
    results = []
    for comp in sorted(df_pcs["component"].unique()):
        df_comp = df_pcs[df_pcs["component"] == comp].reset_index(drop=True)
        label = f"PCS component: {comp}"
        print(f"\n  {comp}: {len(df_comp)} obs, {df_comp['same_country'].sum()} same-country")
        model = build_model(df_comp, coords_data, label=label)
        idata = sample_model(model, label=label)
        results.append(extract_summary(idata, coords_data, label=label))
    return results


def plot_sensitivity(all_results, output_path):
    """Forest plot comparing key parameters across sensitivity runs."""
    fig, axes = plt.subplots(1, 3, figsize=(14, max(6, len(all_results) * 0.5 + 1)))

    labels = [r["label"][:35] for r in all_results]
    y_pos = np.arange(len(labels))

    # μ_bias
    ax = axes[0]
    vals = [r["mu_bias"] for r in all_results]
    lo = [r["mu_bias_hdi"][0] for r in all_results]
    hi = [r["mu_bias_hdi"][1] for r in all_results]
    ax.errorbar(vals, y_pos, xerr=[np.array(vals)-np.array(lo), np.array(hi)-np.array(vals)],
                fmt="o", capsize=4, color="steelblue")
    ax.axvline(0, ls="--", color="gray", alpha=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_title("μ_bias (overall home bias)")
    ax.set_xlabel("z-score units")

    # FR→USA
    ax = axes[1]
    vals = [r["fr_usa"] for r in all_results]
    lo = [r["fr_usa_hdi"][0] for r in all_results]
    hi = [r["fr_usa_hdi"][1] for r in all_results]
    ax.errorbar(vals, y_pos, xerr=[np.array(vals)-np.array(lo), np.array(hi)-np.array(vals)],
                fmt="o", capsize=4, color="tomato")
    ax.axvline(0, ls="--", color="gray", alpha=0.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_title("β_FR→USA")
    ax.set_xlabel("z-score units")

    # σ_bias
    ax = axes[2]
    vals = [r["sigma_bias"] for r in all_results]
    ax.barh(y_pos, vals, color="seagreen", alpha=0.7)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_title("σ_bias (cross-country variation)")
    ax.set_xlabel("z-score units")

    fig.suptitle("Sensitivity Analysis — Model 2 Variants", fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    print(f"\nPlot saved to {output_path}")


def main():
    print("Loading coordinate data...")
    _, coords_data = load_data("pcs")

    all_results = []

    # 1. Prior sensitivity
    print("\n" + "="*60)
    print("SENSITIVITY 1: Prior on σ_bias")
    print("="*60)
    prior_results = run_prior_sensitivity(coords_data)
    all_results.extend(prior_results)

    # 2. Composite TSS
    print("\n" + "="*60)
    print("SENSITIVITY 2: Composite TSS scores")
    print("="*60)
    tss_result = run_tss_comparison(coords_data)
    all_results.append(tss_result)

    # 3. Per-component
    print("\n" + "="*60)
    print("SENSITIVITY 3: Per-PCS-component models")
    print("="*60)
    comp_results = run_per_component(coords_data)
    all_results.extend(comp_results)

    # Summary comparison
    print("\n\n" + "="*60)
    print("SENSITIVITY SUMMARY")
    print("="*60)
    print(f"\n{'Analysis':<38} {'μ_bias':>8} {'σ_bias':>8} {'FR→USA':>8} {'σ':>7} {'Div':>5}")
    print("-" * 78)
    for r in all_results:
        print(f"{r['label'][:37]:<38} {r['mu_bias']:>+8.4f} {r['sigma_bias']:>8.4f} {r['fr_usa']:>+8.4f} {r['sigma']:>7.4f} {r['divergences']:>5}")

    # Plot
    Path("output/plots").mkdir(parents=True, exist_ok=True)
    plot_sensitivity(all_results, "output/plots/sensitivity_analysis.png")

    # Save
    with open("output/sensitivity_results.json", "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"\nResults saved to output/sensitivity_results.json")


if __name__ == "__main__":
    main()
