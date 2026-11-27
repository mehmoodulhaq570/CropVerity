"""Join yield and features into one modelling table (district x harvest year).

Inputs (PROCESSED): wheat_yield_district_year.csv, weather_district_season.csv,
ndvi_district_season.csv. Adds yield_lag1 (the district's previous-year yield).

Output: PROCESSED/model_table.csv
Run from the repo root:
    python -m src.features.build_table            # missing feature files are skipped
    python -m src.features.build_table --strict   # all feature files required
"""

import sys

import pandas as pd

from src.config import PROCESSED

OUT = PROCESSED / "model_table.csv"
FEATURES = ["weather_district_season.csv", "ndvi_district_season.csv"]


def main() -> None:
    strict = "--strict" in sys.argv
    y = pd.read_csv(PROCESSED / "wheat_yield_district_year.csv")
    y = y[["district", "year", "yield_t_ha", "area_ha", "source", "qc_note"]].sort_values(["district", "year"])
    lag = y[["district", "year", "yield_t_ha"]].assign(year=lambda d: d.year + 1)
    df = y.merge(lag.rename(columns={"yield_t_ha": "yield_lag1"}), on=["district", "year"], how="left")

    for name in FEATURES:
        f = PROCESSED / name
        if not f.exists():
            if strict:
                sys.exit(f"missing {name}")
            print(f"skip   {name} (not built yet)")
            continue
        feat = pd.read_csv(f)
        extra = set(zip(feat.district, feat.year)) - set(zip(df.district, df.year))
        df = df.merge(feat, on=["district", "year"], how="left")
        print(f"joined {name}: {feat.shape[1] - 2} columns"
              + (f" ({len(extra)} district-years without yield, dropped)" if extra else ""))

    df.to_csv(OUT, index=False, float_format="%.4f")
    miss = df.isna().mean().mul(100).round(1)
    print(f"{OUT.name}: {len(df)} rows, {df.shape[1]} columns")
    print("missing %: " + ", ".join(f"{c} {v}" for c, v in miss.items() if v > 0))


if __name__ == "__main__":
    main()
