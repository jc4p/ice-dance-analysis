"""Model comparison using LOO-CV (PSIS-LOO)."""

import json
from pathlib import Path

import arviz as az
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    print("Loading model InferenceData files...")
    models = {}
    for name, path in [
        ("M0_no_bias", "output/model_0_idata.nc"),
        ("M1_scalar_bias", "output/model_1_idata.nc"),
        ("M2_hierarchical", "output/model_2_idata.nc"),
        ("M3_mfrm", "output/model_3_idata.nc"),
    ]:
        p = Path(path)
        if not p.exists():
            print(f"  {path} not found — skipping {name}")
            continue
        idata = az.from_netcdf(str(p))
        assert hasattr(idata, "log_likelihood"), f"{name} missing log_likelihood group"
        models[name] = idata
        print(f"  {name}: loaded ({list(idata.groups())})")

    if len(models) < 2:
        print("Need at least 2 models for comparison.")
        return

    print(f"\nComparing {len(models)} models with LOO-CV (PSIS-LOO)...")
    df_comp = az.compare(models, ic="loo")

    print("\n=== LOO-CV Model Comparison ===")
    print(df_comp.to_string())

    # Pairwise ELPD differences
    print("\n=== Pairwise ELPD Differences ===")
    model_names = list(models.keys())
    loo_results = {name: az.loo(idata) for name, idata in models.items()}

    for i in range(len(model_names)):
        for j in range(i + 1, len(model_names)):
            name_a, name_b = model_names[i], model_names[j]
            loo_a, loo_b = loo_results[name_a], loo_results[name_b]

            # Point-wise log-likelihood difference
            ll_a = loo_a.elpd_loo
            ll_b = loo_b.elpd_loo
            diff = ll_a - ll_b

            se_a = loo_a.se
            se_b = loo_b.se
            # Approximate SE of difference (conservative: treat as independent)
            se_diff = np.sqrt(se_a**2 + se_b**2)

            print(f"\n  {name_a} vs {name_b}:")
            print(f"    ELPD({name_a}) = {ll_a:.1f} (SE={se_a:.1f})")
            print(f"    ELPD({name_b}) = {ll_b:.1f} (SE={se_b:.1f})")
            print(f"    Δ ELPD = {diff:.1f} (SE ≈ {se_diff:.1f})")
            if abs(diff) > 2 * se_diff:
                winner = name_a if diff > 0 else name_b
                print(f"    → {winner} is clearly better")
            else:
                print(f"    → Difference within noise")

    # Pareto k diagnostics
    print("\n=== Pareto k Diagnostics ===")
    for name, loo_r in loo_results.items():
        pk = loo_r.pareto_k
        n_bad = int(np.sum(pk > 0.7))
        n_total = len(pk)
        print(f"  {name}: {n_bad}/{n_total} observations with Pareto k > 0.7 ({n_bad/n_total*100:.1f}%)")

    # Plot
    Path("output/plots").mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4))
    az.plot_compare(df_comp, ax=ax)
    ax.set_title("LOO-CV Model Comparison (PSIS-LOO)")
    fig.tight_layout()
    fig.savefig("output/plots/model_comparison.png", dpi=150)
    print("\nPlot saved to output/plots/model_comparison.png")

    # Save comparison table
    comp_dict = df_comp.reset_index().to_dict(orient="records")
    with open("output/model_comparison.json", "w") as f:
        json.dump(comp_dict, f, indent=2, default=str)
    print("Table saved to output/model_comparison.json")


if __name__ == "__main__":
    main()
