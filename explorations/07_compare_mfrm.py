"""Compare Model 2 (hierarchical on z-scores) vs Model 3 (MFRM on raw scores).

Extracts posterior summaries, compares bias estimates, checks convergence,
and prints a full comparison for the report.
"""

import json

import arviz as az
import numpy as np
import pandas as pd


def load_models():
    idata2 = az.from_netcdf("output/model_2_idata.nc")
    idata3 = az.from_netcdf("output/model_3_idata.nc")
    coords = json.load(open("data/coords.json"))
    return idata2, idata3, coords


def convergence_diagnostics(idata, label):
    print(f"\n=== Convergence: {label} ===")
    divergences = int(idata.sample_stats["diverging"].sum())
    n_draws = int(idata.sample_stats["diverging"].size)
    print(f"  Divergences: {divergences}/{n_draws} ({divergences/n_draws*100:.2f}%)")

    rhat = az.rhat(idata)
    rhat_max = max(float(rhat[v].max()) for v in rhat.data_vars)
    print(f"  R-hat max: {rhat_max:.4f}")

    ess = az.ess(idata)
    ess_bulk_min = min(float(ess[v].min()) for v in ess.data_vars)
    ess_tail = az.ess(idata, method="tail")
    ess_tail_min = min(float(ess_tail[v].min()) for v in ess_tail.data_vars)
    print(f"  ESS bulk min: {ess_bulk_min:.0f}")
    print(f"  ESS tail min: {ess_tail_min:.0f}")

    ok = divergences == 0 and rhat_max < 1.01 and ess_bulk_min >= 400
    print(f"  Status: {'PASS' if ok else 'ISSUES DETECTED'}")
    return {
        "divergences": divergences,
        "n_draws": n_draws,
        "rhat_max": rhat_max,
        "ess_bulk_min": ess_bulk_min,
        "ess_tail_min": ess_tail_min,
        "ok": ok,
    }


def compare_bias(idata2, idata3, coords):
    """Compare country bias estimates between Model 2 and Model 3."""
    countries = coords["judge_countries"]

    # Model 2 uses "country_bias" as var name
    m2_var = "country_bias"
    m3_var = "country_bias"

    rows = []
    for c in countries:
        m2_samples = idata2.posterior[m2_var].sel(judge_country=c).values.flatten()
        m3_samples = idata3.posterior[m3_var].sel(judge_country=c).values.flatten()

        m2_mean = np.mean(m2_samples)
        m3_mean = np.mean(m3_samples)
        m2_hdi = az.hdi(m2_samples, hdi_prob=0.94)
        m3_hdi = az.hdi(m3_samples, hdi_prob=0.94)
        m2_ppos = np.mean(m2_samples > 0)
        m3_ppos = np.mean(m3_samples > 0)

        rows.append({
            "country": c,
            "m2_mean": m2_mean,
            "m2_lo": m2_hdi[0],
            "m2_hi": m2_hdi[1],
            "m2_ppos": m2_ppos,
            "m3_mean": m3_mean,
            "m3_lo": m3_hdi[0],
            "m3_hi": m3_hdi[1],
            "m3_ppos": m3_ppos,
            "delta": m3_mean - m2_mean,
        })

    df = pd.DataFrame(rows).sort_values("m2_mean", ascending=False)

    print("\n=== Country Bias Comparison (M2 z-scored vs M3 raw-score) ===")
    print(f"NOTE: M2 units = within-panel SD; M3 units = raw score points")
    print(f"\n{'Country':<8} {'M2 β':>7} {'M2 94%HDI':>16} {'M3 β':>7} {'M3 94%HDI':>16} {'M2 P>0':>7} {'M3 P>0':>7}")
    print("-" * 75)
    for _, r in df.iterrows():
        print(f"{r['country']:<8} {r['m2_mean']:>+7.3f} [{r['m2_lo']:>+6.3f},{r['m2_hi']:>+6.3f}]"
              f" {r['m3_mean']:>+7.3f} [{r['m3_lo']:>+6.3f},{r['m3_hi']:>+6.3f}]"
              f" {r['m2_ppos']:>7.3f} {r['m3_ppos']:>7.3f}")

    return df


def rank_order_comparison(df):
    """Check if the rank ordering of countries by bias changed."""
    m2_rank = df.sort_values("m2_mean", ascending=False)["country"].tolist()
    m3_rank = df.sort_values("m3_mean", ascending=False)["country"].tolist()

    print("\n=== Rank Order Comparison ===")
    print(f"{'Rank':<6} {'M2':>8} {'M3':>8}")
    print("-" * 24)
    for i, (c2, c3) in enumerate(zip(m2_rank, m3_rank), 1):
        marker = " *" if c2 != c3 else ""
        print(f"{i:<6} {c2:>8} {c3:>8}{marker}")

    # Rank correlation
    from scipy.stats import spearmanr
    m2_means = df.set_index("country")["m2_mean"]
    m3_means = df.set_index("country")["m3_mean"]
    common = m2_means.index
    r, p = spearmanr(m2_means[common], m3_means[common])
    print(f"\nSpearman rank correlation: {r:.4f} (p={p:.4e})")


def compare_hyperparams(idata2, idata3):
    """Compare hyperparameters between models."""
    print("\n=== Hyperparameter Comparison ===")

    params = [
        ("mu_bias", "μ_bias (avg home bias)"),
        ("sigma_bias", "σ_bias (cross-country variation)"),
        ("fr_underscoring_usa", "β_FR→USA"),
    ]

    for var, label in params:
        m2_s = idata2.posterior[var].values.flatten()
        m3_s = idata3.posterior[var].values.flatten()
        m2_hdi = az.hdi(m2_s, hdi_prob=0.94)
        m3_hdi = az.hdi(m3_s, hdi_prob=0.94)

        print(f"\n{label}:")
        print(f"  M2: {np.mean(m2_s):>+.4f} [{m2_hdi[0]:>+.4f}, {m2_hdi[1]:>+.4f}] (z-score units)")
        print(f"  M3: {np.mean(m3_s):>+.4f} [{m3_hdi[0]:>+.4f}, {m3_hdi[1]:>+.4f}] (raw score units)")

    # Residual sigma
    m2_sigma = idata2.posterior["sigma"].values.flatten()
    m3_sigma = idata3.posterior["sigma"].values.flatten()
    print(f"\nσ (residual):")
    print(f"  M2: {np.mean(m2_sigma):.4f} (z-score SD)")
    print(f"  M3: {np.mean(m3_sigma):.4f} (raw score points)")


def skater_ability_summary(idata3, coords):
    """Summarize skater ability estimates from Model 3."""
    print("\n=== Skater Ability Estimates (Model 3 only) ===")

    sigma_theta = idata3.posterior["sigma_theta"].values.flatten()
    print(f"σ_θ (ability spread): mean={np.mean(sigma_theta):.4f}, "
          f"94% HDI=[{np.percentile(sigma_theta, 3):.4f}, {np.percentile(sigma_theta, 97):.4f}]")

    ability = az.summary(idata3, var_names=["skater_ability"], hdi_prob=0.94)
    ability.index = coords["skaters"]
    ability_sorted = ability.sort_values("mean", ascending=False)

    # Pretty-print names
    def fmt_name(s):
        parts = s.split("_")
        return " ".join(p.capitalize() for p in parts)

    print(f"\nTop 15:")
    print(f"{'Skater':<50} {'Ability':>8} {'SD':>7} {'94% HDI':>20}")
    print("-" * 90)
    for sk, row in ability_sorted.head(15).iterrows():
        print(f"{fmt_name(sk):<50} {row['mean']:>+8.3f} {row['sd']:>7.3f} "
              f"[{row['hdi_3%']:>+7.3f}, {row['hdi_97%']:>+7.3f}]")

    print(f"\nBottom 10:")
    print(f"{'Skater':<50} {'Ability':>8} {'SD':>7} {'94% HDI':>20}")
    print("-" * 90)
    for sk, row in ability_sorted.tail(10).iterrows():
        print(f"{fmt_name(sk):<50} {row['mean']:>+8.3f} {row['sd']:>7.3f} "
              f"[{row['hdi_3%']:>+7.3f}, {row['hdi_97%']:>+7.3f}]")

    return ability_sorted


def segment_component_check(idata3):
    """Sanity-check segment and component estimates."""
    print("\n=== Segment Intercepts (Model 3) ===")
    seg = az.summary(idata3, var_names=["segment_intercept"], hdi_prob=0.94)
    for i, row in seg.iterrows():
        print(f"  {i}: {row['mean']:.3f} [{row['hdi_3%']:.3f}, {row['hdi_97%']:.3f}]")

    print("\n=== Component Effects (Model 3) ===")
    comp = az.summary(idata3, var_names=["component_effect"], hdi_prob=0.94)
    for i, row in comp.iterrows():
        print(f"  {i}: {row['mean']:.3f} [{row['hdi_3%']:.3f}, {row['hdi_97%']:.3f}]")


def sign_agreement(idata2, idata3, coords):
    """How often do M2 and M3 agree on sign and significance of bias?"""
    countries = coords["judge_countries"]

    agree_sign = 0
    agree_sig = 0
    total = 0
    for c in countries:
        m2_s = idata2.posterior["country_bias"].sel(judge_country=c).values.flatten()
        m3_s = idata3.posterior["country_bias"].sel(judge_country=c).values.flatten()

        m2_mean = np.mean(m2_s)
        m3_mean = np.mean(m3_s)

        m2_hdi = az.hdi(m2_s, hdi_prob=0.94)
        m3_hdi = az.hdi(m3_s, hdi_prob=0.94)

        m2_sig = (m2_hdi[0] > 0) or (m2_hdi[1] < 0)
        m3_sig = (m3_hdi[0] > 0) or (m3_hdi[1] < 0)

        if np.sign(m2_mean) == np.sign(m3_mean):
            agree_sign += 1
        if m2_sig == m3_sig:
            agree_sig += 1
        total += 1

    print(f"\n=== Sign & Significance Agreement ===")
    print(f"  Same sign: {agree_sign}/{total} ({agree_sign/total*100:.0f}%)")
    print(f"  Same significance (94% HDI excludes 0): {agree_sig}/{total} ({agree_sig/total*100:.0f}%)")


def main():
    print("Loading models...")
    idata2, idata3, coords = load_models()

    diag2 = convergence_diagnostics(idata2, "Model 2 (hierarchical, z-scored)")
    diag3 = convergence_diagnostics(idata3, "Model 3 (MFRM, raw scores)")

    compare_hyperparams(idata2, idata3)
    bias_df = compare_bias(idata2, idata3, coords)
    rank_order_comparison(bias_df)
    sign_agreement(idata2, idata3, coords)
    abilities = skater_ability_summary(idata3, coords)
    segment_component_check(idata3)

    print("\n=== DONE ===")


if __name__ == "__main__":
    main()
