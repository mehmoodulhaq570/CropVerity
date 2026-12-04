"""Forecast one new season (default 2026) before the official yields are out.

Trains the main model (trend + XGBoost) on every year in the model table and
predicts the new year per district, with the same 80% conformal range as in
train.py. Inputs for the new year come from PROCESSED/forecast_<year>/
(built by `python -m src.features.weather --year <year>` and
`python -m src.features.ndvi --year <year>`). yield_lag1 is the last known yield.

Punjab average: district forecasts weighted by the last known wheat area,
because the new year's area is not published yet.

Unusual-season check: for each feature, the Punjab mean of the new year is
compared with the training years. Record highs or lows are flagged, because
the 2019 failure came from a season outside the training range.

Outputs in results/01_baseline_loyo/:
    forecast_<year>.csv           one row per district
    forecast_<year>_season.csv    feature means: new year against training years
    forecast_<year>.meta.json     date made, training years, range width
Run from the repo root:
    python -m src.models.forecast            # 2026
    python -m src.models.forecast --year 2027
"""

import argparse
import json
from datetime import date

import numpy as np
import pandas as pd

from src.config import PROCESSED, REPO
from src.models.train import CANDIDATES, COVERAGE, conformal_q, fit_predict

OUT = REPO / "results" / "01_baseline_loyo"


def new_season(table: pd.DataFrame, year: int) -> pd.DataFrame:
    folder = PROCESSED / f"forecast_{year}"
    last = table.sort_values("year").groupby("district").tail(1)
    rows = pd.DataFrame({"district": last.district, "year": year,
                         "yield_lag1": last.yield_t_ha.to_numpy(),
                         "last_year": last.year.to_numpy(),
                         "last_area_ha": last.area_ha.to_numpy()})
    for name in ("weather_district_season.csv", "ndvi_district_season.csv"):
        feat = pd.read_csv(folder / name)
        rows = rows.merge(feat[feat.year == year], on=["district", "year"], how="left")
    return rows.reset_index(drop=True)


def season_check(train: pd.DataFrame, new: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    hist = train.groupby("year")[feats].mean()
    now = new[feats].mean()
    out = []
    for f in feats:
        h = hist[f].dropna()
        flag = "record high" if now[f] > h.max() else "record low" if now[f] < h.min() else ""
        out.append({"feature": f, "new_year": now[f], "train_min": h.min(), "train_mean": h.mean(),
                    "train_max": h.max(), "rank_of_years": int((h < now[f]).sum()) + 1,
                    "n_years": len(h) + 1, "flag": flag})
    return pd.DataFrame(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026)
    a = ap.parse_args()

    table = pd.read_csv(PROCESSED / "model_table.csv")
    train = table.dropna(subset=["yield_t_ha"])
    train = train[train.year < a.year]
    feats = [c for c in CANDIDATES if c in train.columns]
    new = new_season(train, a.year)
    miss = new[feats].isna().mean()
    if miss.max() > 0:
        print("missing in new season (%): " + ", ".join(f"{c} {v * 100:.0f}" for c, v in miss.items() if v))

    q = conformal_q(train, feats)
    new["reference"] = fit_predict("reference", train, new, feats)
    new["pred"] = fit_predict("xgboost", train, new, feats)
    new["lo"], new["hi"] = new.pred * (1 - q), new.pred * (1 + q)
    new["change_vs_last_pct"] = (new.pred / new.yield_lag1 - 1) * 100

    w = new.last_area_ha
    punjab = {k: float(np.average(new[k], weights=w)) for k in ("pred", "lo", "hi", "reference", "yield_lag1")}
    season = season_check(train, new, feats)

    OUT.mkdir(exist_ok=True)
    cols = ["district", "year", "pred", "lo", "hi", "reference", "yield_lag1", "change_vs_last_pct",
            "last_year", "last_area_ha"] + [f for f in feats if f != "yield_lag1"]
    new[cols].sort_values("district").to_csv(OUT / f"forecast_{a.year}.csv", index=False, float_format="%.4f")
    season.to_csv(OUT / f"forecast_{a.year}_season.csv", index=False, float_format="%.3f")
    meta = {"year": a.year, "made_on": date.today().isoformat(), "data_cutoff": f"{a.year}-03-31",
            "model": "trend + XGBoost (src/models/train.py)", "train_years": [int(train.year.min()), int(train.year.max())],
            "train_rows": len(train), "coverage": COVERAGE, "range_q": round(q, 4),
            "punjab_area_weighted_t_ha": {k: round(v, 3) for k, v in punjab.items()},
            "weights": f"wheat area in {int(new.last_year.max())} (new-year area not yet published)"}
    (OUT / f"forecast_{a.year}.meta.json").write_text(json.dumps(meta, indent=2))

    print(f"\n{a.year} forecast, trained on {meta['train_years'][0]}-{meta['train_years'][1]} "
          f"({len(train)} rows), {COVERAGE:.0%} range +/-{q * 100:.1f}%")
    print(f"Punjab (area-weighted): {punjab['pred']:.2f} t/ha, range {punjab['lo']:.2f}-{punjab['hi']:.2f}; "
          f"trend only {punjab['reference']:.2f}; last year {punjab['yield_lag1']:.2f}")
    print("\n" + new[["district", "pred", "lo", "hi", "yield_lag1", "change_vs_last_pct"]]
          .sort_values("change_vs_last_pct").round(2).to_string(index=False))
    print("\nSeason against training years (Punjab means):")
    print(season.round(2).to_string(index=False))
    print(f"\nwritten to {OUT}")


if __name__ == "__main__":
    main()
