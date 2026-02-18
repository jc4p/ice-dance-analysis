# /// script
# dependencies = ["pandas", "pyarrow"]
# ///
import pandas as pd

df = pd.read_parquet("/home/kasra/work/ice-dancing-analysis/data/pcs_observations.parquet")

print("=== SHAPE ===")
print(df.shape)

print("\n=== COLUMNS & DTYPES ===")
print(df.dtypes)

print("\n=== raw_score distribution ===")
print(df["raw_score"].describe())

print("\n=== z_score distribution ===")
print(df["z_score"].describe())

print("\n=== UNIQUE COUNTS ===")
for col in ["judge_country", "skater_country", "skater_slug", "component", "event", "segment"]:
    if col in df.columns:
        print(f"  {col}: {df[col].nunique()}")
    else:
        print(f"  {col}: COLUMN NOT FOUND")

print("\n=== SAMPLE 5 ROWS ===")
print(df.sample(5, random_state=42).to_string())
