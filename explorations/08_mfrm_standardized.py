"""Standardized comparison: M3 bias / M3 residual sigma, for apples-to-apples with M2.

Also check which parameters have bad R-hat / ESS to understand convergence issues.
"""

import json

import arviz as az
import numpy as np


def main():
    idata2 = az.from_netcdf("output/model_2_idata.nc")
    idata3 = az.from_netcdf("output/model_3_idata.nc")
    coords = json.load(open("data/coords.json"))
    countries = coords["judge_countries"]

    m3_sigma = np.mean(idata3.posterior["sigma"].values.flatten())
    m2_sigma = np.mean(idata2.posterior["sigma"].values.flatten())

    print(f"M2 residual σ: {m2_sigma:.4f} (z-score units)")
    print(f"M3 residual σ: {m3_sigma:.4f} (raw score points)")
    print(f"Implied scale: 1 z-score ≈ {m3_sigma/m2_sigma:.4f} raw points? No — different scales\n")

    # Standardize M3 bias by dividing by M3 sigma
    print("=== Standardized Bias (β / residual σ) ===")
    print(f"{'Country':<8} {'M2 β/σ':>8} {'M3 β/σ':>8} {'Δ':>8}")
    print("-" * 36)
    for c in sorted(countries, key=lambda c: -np.mean(idata2.posterior["country_bias"].sel(judge_country=c).values)):
        m2_mean = np.mean(idata2.posterior["country_bias"].sel(judge_country=c).values.flatten())
        m3_mean = np.mean(idata3.posterior["country_bias"].sel(judge_country=c).values.flatten())
        m2_std = m2_mean / m2_sigma
        m3_std = m3_mean / m3_sigma
        print(f"{c:<8} {m2_std:>+8.3f} {m3_std:>+8.3f} {m3_std - m2_std:>+8.3f}")

    # Per-variable convergence diagnostics for M3
    print("\n=== Per-Variable Convergence (Model 3) ===")
    rhat = az.rhat(idata3)
    ess = az.ess(idata3)

    for var in sorted(rhat.data_vars):
        rh_max = float(rhat[var].max())
        ess_min = float(ess[var].min())
        flag = ""
        if rh_max > 1.01:
            flag += " ⚠ R-hat"
        if ess_min < 400:
            flag += " ⚠ ESS"
        if flag:
            print(f"  {var:<25} R-hat max={rh_max:.4f}  ESS min={ess_min:.0f}{flag}")


if __name__ == "__main__":
    main()
