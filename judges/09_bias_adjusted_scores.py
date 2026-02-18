"""Bias-adjusted scores using Model 2 posterior."""

import json
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd


PCS_FACTOR = {"rhythm_dance": 4 / 3, "free_dance": 2.0}


def load_data():
    df = pd.read_parquet("data/pcs_observations.parquet")
    coords_data = json.load(open("data/coords.json"))
    idata = az.from_netcdf("output/model_2_idata.nc")
    return df, coords_data, idata


def compute_bias_adjustment(df, idata, coords_data):
    """Compute per-observation bias adjustment from Model 2 posterior means."""
    # Country bias posterior means
    beta_mean = idata.posterior["country_bias"].mean(dim=["chain", "draw"]).values
    fr_usa_mean = float(idata.posterior["fr_underscoring_usa"].mean())

    # Per-observation adjustment
    bias_adj = (
        beta_mean[df["judge_country_idx"].values] * df["same_country"].values
        + fr_usa_mean * df["fr_judging_usa"].values
    )
    return bias_adj, beta_mean, fr_usa_mean


def back_transform(df):
    """Compute group stats for back-transforming z-scores to raw PCS scale."""
    group_stats = (
        df.groupby(["event", "segment", "component"])["raw_score"]
        .agg(["mean", "std"])
        .rename(columns={"mean": "group_mean", "std": "group_std"})
    )
    return group_stats


def main():
    print("Loading data and Model 2 posterior...")
    df, coords_data, idata = load_data()
    print(f"  {len(df)} observations")

    # Compute bias adjustments
    print("Computing bias adjustments...")
    bias_adj, beta_mean, fr_usa_mean = compute_bias_adjustment(df, idata, coords_data)

    df = df.copy()
    df["bias_adjustment"] = bias_adj
    df["adjusted_z"] = df["z_score"] - bias_adj

    # Back-transform to raw scale
    print("Back-transforming to raw PCS scale...")
    group_stats = back_transform(df)
    df = df.join(group_stats, on=["event", "segment", "component"])
    df["adjusted_raw"] = df["adjusted_z"] * df["group_std"] + df["group_mean"]

    # Summary of adjustments
    adjusted_mask = df["bias_adjustment"].abs() > 1e-6
    print(f"\n  {adjusted_mask.sum()} observations adjusted ({adjusted_mask.sum()/len(df)*100:.1f}%)")
    print(f"  Mean adjustment (adjusted obs): {df.loc[adjusted_mask, 'bias_adjustment'].mean():.4f} z-score units")
    print(f"  Mean raw score change: {(df.loc[adjusted_mask, 'adjusted_raw'] - df.loc[adjusted_mask, 'raw_score']).mean():.3f} points")

    # Aggregate: per-skater total PCS per event-segment
    # Original: mean raw score across judges per component, sum components, apply factor
    # Adjusted: same but with adjusted_raw
    print("\nAggregating to per-skater total PCS...")
    results = []

    for (event, segment), seg_df in df.groupby(["event", "segment"]):
        factor = PCS_FACTOR[segment]

        for skater, sk_df in seg_df.groupby("skater_slug"):
            skater_country = sk_df["skater_country"].iloc[0]

            # Original: mean across judges per component, then sum, then factor
            orig_by_comp = sk_df.groupby("component")["raw_score"].mean()
            orig_total = orig_by_comp.sum() * factor

            # Adjusted
            adj_by_comp = sk_df.groupby("component")["adjusted_raw"].mean()
            adj_total = adj_by_comp.sum() * factor

            results.append({
                "event": event,
                "segment": segment,
                "skater_slug": skater,
                "skater_country": skater_country,
                "original_pcs": round(float(orig_total), 2),
                "adjusted_pcs": round(float(adj_total), 2),
                "pcs_change": round(float(adj_total - orig_total), 2),
            })

    results_df = pd.DataFrame(results)

    # Compute rankings
    print("Computing rankings...")
    rank_changes = []

    for (event, segment), grp in results_df.groupby(["event", "segment"]):
        grp = grp.sort_values("original_pcs", ascending=False).reset_index(drop=True)
        grp["original_rank"] = range(1, len(grp) + 1)
        grp = grp.sort_values("adjusted_pcs", ascending=False).reset_index(drop=True)
        grp["adjusted_rank"] = range(1, len(grp) + 1)
        grp = grp.sort_values("original_rank")
        grp["rank_change"] = grp["original_rank"] - grp["adjusted_rank"]
        rank_changes.append(grp)

    rank_df = pd.concat(rank_changes, ignore_index=True)

    # Print rank changes summary
    print("\n=== Rank Changes Summary ===")
    has_change = rank_df[rank_df["rank_change"] != 0]
    n_events = rank_df.groupby(["event", "segment"]).ngroups
    n_events_with_changes = has_change.groupby(["event", "segment"]).ngroups
    print(f"  {n_events_with_changes}/{n_events} event-segments had ranking changes")
    print(f"  {len(has_change)} total skater-segment rank changes")

    # Show events with rank changes
    print("\n=== Events with Rank Changes ===")
    for (event, segment), grp in rank_df.groupby(["event", "segment"]):
        changed = grp[grp["rank_change"] != 0].sort_values("rank_change", ascending=False)
        if len(changed) == 0:
            continue
        print(f"\n  {event} {segment}:")
        for _, row in changed.iterrows():
            direction = "↑" if row["rank_change"] > 0 else "↓"
            print(
                f"    {row['skater_slug'][:40]:<42} "
                f"{row['skater_country']:<4} "
                f"#{int(row['original_rank'])} → #{int(row['adjusted_rank'])} "
                f"({direction}{abs(int(row['rank_change']))}) "
                f"PCS: {row['original_pcs']:.2f} → {row['adjusted_pcs']:.2f} "
                f"({row['pcs_change']:+.2f})"
            )

    # Olympics detail
    print("\n=== Olympics Detail ===")
    for segment in ["rhythm_dance", "free_dance"]:
        oly = rank_df[(rank_df["event"] == "oly") & (rank_df["segment"] == segment)]
        if len(oly) == 0:
            continue
        oly = oly.sort_values("adjusted_rank")
        print(f"\n  Olympics {segment}:")
        print(f"  {'Rank':<5} {'Adj':>4} {'Skater':<42} {'Country':<5} {'Orig PCS':>9} {'Adj PCS':>9} {'Δ PCS':>7}")
        print(f"  {'-'*82}")
        for _, row in oly.head(15).iterrows():
            marker = "*" if row["rank_change"] != 0 else " "
            print(
                f"  {int(row['original_rank']):<5} {int(row['adjusted_rank']):>4}{marker} "
                f"{row['skater_slug'][:40]:<42} "
                f"{row['skater_country']:<5} "
                f"{row['original_pcs']:>9.2f} {row['adjusted_pcs']:>9.2f} {row['pcs_change']:>+7.2f}"
            )

    # Save output
    Path("output").mkdir(exist_ok=True)
    output = {
        "model": "Model 2 (hierarchical per-country bias + FR→USA)",
        "country_bias_means": {
            c: round(float(beta_mean[i]), 4)
            for i, c in enumerate(coords_data["judge_countries"])
        },
        "fr_usa_bias_mean": round(fr_usa_mean, 4),
        "pcs_factors": PCS_FACTOR,
        "results": rank_df.to_dict(orient="records"),
    }
    with open("output/adjusted_scores.json", "w") as f:
        json.dump(output, f, indent=2, default=str)
    print("\nSaved to output/adjusted_scores.json")

    # Summary stats
    print("\n=== Summary Statistics ===")
    print(f"  Max PCS increase (bias removed): {rank_df['pcs_change'].min():.2f} (negative = score decreased after removing inflation)")
    print(f"  Max PCS decrease: {rank_df['pcs_change'].max():.2f}")
    top_losers = rank_df.nsmallest(5, "pcs_change")[["event", "segment", "skater_slug", "skater_country", "pcs_change"]]
    print("\n  Biggest PCS reductions (most inflated by bias):")
    for _, row in top_losers.iterrows():
        print(f"    {row['event']} {row['segment']}: {row['skater_slug'][:35]} ({row['skater_country']}) {row['pcs_change']:+.2f}")

    top_gainers = rank_df.nlargest(5, "pcs_change")[["event", "segment", "skater_slug", "skater_country", "pcs_change"]]
    print("\n  Biggest PCS gains (most penalized by bias):")
    for _, row in top_gainers.iterrows():
        print(f"    {row['event']} {row['segment']}: {row['skater_slug'][:35]} ({row['skater_country']}) {row['pcs_change']:+.2f}")


if __name__ == "__main__":
    main()
