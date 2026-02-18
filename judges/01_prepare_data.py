"""Transform raw scraped JSON into analysis-ready parquet files."""

import argparse
import json
from pathlib import Path

import pandas as pd


DATA_DIR = Path("data")
INPUT_FILE = DATA_DIR / "2526_detailed_scores.json"
EXCLUDED_COMPETITIONS = {"wjc", "olyt"}
PCS_COMPONENTS = ["composition", "presentation", "skating_skills"]


def load_events(path: Path) -> list[dict]:
    with open(path) as f:
        return json.load(f)


def flatten_pcs(events: list[dict]) -> pd.DataFrame:
    """One row per judge x skater x segment x component."""
    rows = []
    for evt in events:
        code = evt["competition"]
        if code in EXCLUDED_COMPETITIONS:
            continue
        segments = evt["segments"]
        if not segments:
            continue
        for seg_name, seg in segments.items():
            judges_lookup = {j["slug"]: j["country"] for j in seg["judges"]}
            for skater in seg["skaters"]:
                for judge_slug, components in skater["pcs_components"].items():
                    judge_country = judges_lookup[judge_slug]
                    for comp_name, score in components.items():
                        rows.append({
                            "event": code,
                            "segment": seg_name,
                            "judge_slug": judge_slug,
                            "judge_country": judge_country,
                            "skater_slug": skater["slug"],
                            "skater_country": skater["country"],
                            "component": comp_name,
                            "raw_score": float(score),
                        })
    return pd.DataFrame(rows)


def flatten_tss(events: list[dict]) -> pd.DataFrame:
    """One row per judge x skater x segment (composite scores)."""
    rows = []
    for evt in events:
        code = evt["competition"]
        if code in EXCLUDED_COMPETITIONS:
            continue
        segments = evt["segments"]
        if not segments:
            continue
        for seg_name, seg in segments.items():
            judges_lookup = {j["slug"]: j["country"] for j in seg["judges"]}
            for skater in seg["skaters"]:
                for judge_slug, score_data in skater["judge_scores"].items():
                    judge_country = judges_lookup[judge_slug]
                    rows.append({
                        "event": code,
                        "segment": seg_name,
                        "judge_slug": judge_slug,
                        "judge_country": judge_country,
                        "skater_slug": skater["slug"],
                        "skater_country": skater["country"],
                        "raw_score": float(score_data["score"]),
                    })
    return pd.DataFrame(rows)


def add_z_scores(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Z-score raw_score within each group."""
    stats = df.groupby(group_cols)["raw_score"].transform
    df["z_score"] = (df["raw_score"] - stats("mean")) / stats("std")
    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df["same_country"] = (df["judge_country"] == df["skater_country"]).astype(int)
    df["fr_judging_usa"] = (
        (df["judge_country"] == "FRA") & (df["skater_country"] == "USA")
    ).astype(int)
    return df


def add_indices(df: pd.DataFrame, coords: dict) -> pd.DataFrame:
    jc_map = {c: i for i, c in enumerate(coords["judge_countries"])}
    sc_map = {c: i for i, c in enumerate(coords["skater_countries"])}
    sk_map = {s: i for i, s in enumerate(coords["skaters"])}

    df["judge_country_idx"] = df["judge_country"].map(jc_map)
    df["skater_country_idx"] = df["skater_country"].map(sc_map)
    df["skater_idx"] = df["skater_slug"].map(sk_map)
    return df


def build_coords(pcs_df: pd.DataFrame) -> dict:
    return {
        "judge_countries": sorted(pcs_df["judge_country"].unique().tolist()),
        "skater_countries": sorted(pcs_df["skater_country"].unique().tolist()),
        "skaters": sorted(pcs_df["skater_slug"].unique().tolist()),
    }


def check_z_scores(df: pd.DataFrame, group_cols: list[str], label: str):
    grouped = df.groupby(group_cols)["z_score"]
    means = grouped.mean()
    stds = grouped.std()
    max_mean = means.abs().max()
    min_std = stds.min()
    max_std = stds.max()
    assert max_mean < 1e-10, f"{label} z-score mean too large: {max_mean}"
    assert abs(min_std - 1.0) < 1e-10, f"{label} z-score std too low: {min_std}"
    assert abs(max_std - 1.0) < 1e-10, f"{label} z-score std too high: {max_std}"
    print(f"  {label} z-scores OK (max |mean|={max_mean:.2e}, std range=[{min_std:.6f}, {max_std:.6f}])")


def sanity_checks(pcs_df: pd.DataFrame, tss_df: pd.DataFrame):
    print("\n=== Sanity Checks ===")

    # No NaNs
    assert pcs_df.isna().sum().sum() == 0, f"PCS has NaN values:\n{pcs_df.isna().sum()}"
    assert tss_df.isna().sum().sum() == 0, f"TSS has NaN values:\n{tss_df.isna().sum()}"
    print("  No NaN values: OK")

    # Z-score checks
    check_z_scores(pcs_df, ["event", "segment", "component"], "PCS")
    check_z_scores(tss_df, ["event", "segment"], "TSS")

    # Summary stats
    n_events = pcs_df["event"].nunique()
    n_skaters = pcs_df["skater_slug"].nunique()
    n_judge_countries = pcs_df["judge_country"].nunique()
    n_obs_pcs = len(pcs_df)
    n_obs_tss = len(tss_df)
    n_same = pcs_df["same_country"].sum()

    print(f"\n=== Summary ===")
    print(f"  n_events:          {n_events}")
    print(f"  n_skaters:         {n_skaters}")
    print(f"  n_judge_countries: {n_judge_countries}")
    print(f"  n_obs_pcs:         {n_obs_pcs}")
    print(f"  n_obs_tss:         {n_obs_tss}")
    print(f"  n_same_country:    {n_same}")

    # Components should be exactly the 3 expected
    actual_components = sorted(pcs_df["component"].unique())
    assert actual_components == PCS_COMPONENTS, f"Unexpected components: {actual_components}"
    print(f"  PCS components:    {actual_components}")


def main():
    parser = argparse.ArgumentParser(description="Prepare ice dance analysis data")
    parser.add_argument("--dry-run", action="store_true", help="Print summary only, don't save")
    args = parser.parse_args()

    events = load_events(INPUT_FILE)

    # Flatten
    pcs_df = flatten_pcs(events)
    tss_df = flatten_tss(events)

    # Z-score
    pcs_df = add_z_scores(pcs_df, ["event", "segment", "component"])
    tss_df = add_z_scores(tss_df, ["event", "segment"])

    # Indicators
    pcs_df = add_indicators(pcs_df)
    tss_df = add_indicators(tss_df)

    # Coords and indices (build from PCS which is the superset)
    coords = build_coords(pcs_df)
    pcs_df = add_indices(pcs_df, coords)
    tss_df = add_indices(tss_df, coords)

    # Sanity checks
    sanity_checks(pcs_df, tss_df)

    if args.dry_run:
        print("\n--dry-run: skipping file writes")
        return

    # Save
    pcs_df.to_parquet(DATA_DIR / "pcs_observations.parquet", index=False)
    tss_df.to_parquet(DATA_DIR / "tss_observations.parquet", index=False)
    with open(DATA_DIR / "coords.json", "w") as f:
        json.dump(coords, f, indent=2)

    print(f"\nSaved:")
    print(f"  {DATA_DIR / 'pcs_observations.parquet'} ({len(pcs_df)} rows)")
    print(f"  {DATA_DIR / 'tss_observations.parquet'} ({len(tss_df)} rows)")
    print(f"  {DATA_DIR / 'coords.json'}")


if __name__ == "__main__":
    main()
