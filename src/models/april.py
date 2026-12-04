"""Step A (April update): a second forecast on 15 April, tested past-only like 02.

Same model as 02 (XGBoost on the gap from the district trend, 80% conformal ranges from
one-year-ahead errors), with the 31 March inputs plus the April inputs from
src.features.april. Compared with 02 on 2015-2025; a gain only counts if it also holds
on 2021-2025.
    main   all April inputs
    alt    April weather only (no late-March NDVI)

Also makes the 15 April 2026 forecast (trained on 2008-2025).
Outputs in results/07_april_update/.
Run from the repo root (about 4 minutes):
    python -m src.models.april
"""

import json

import pandas as pd

import src.models.train as T
from src.config import PROCESSED, REPO

OUT = REPO / "results" / "07_april_update"
APRIL_WX = ["rain_apr_mm", "heavy_rain_days_apr", "tmax_apr_c", "heat_days_apr_35"]
APRIL_NDVI = ["ndvi_late_mar", "ndvi_drop"]
DEV, CHECK = range(2015, 2021), range(2021, 2026)


def scores(pred: pd.DataFrame) -> dict:
    x = pred[pred.model == "xgboost"]
    ape = (x.pred - x.yield_t_ha).abs() / x.yield_t_ha * 100
    r = {}
    for tag, yrs in (("2015-2025", range(2015, 2026)), ("2015-2020", DEV), ("2021-2025", CHECK),
                     ("2019", [2019]), ("2015", [2015])):
        m = x.year.isin(yrs)
        r[tag] = {"error": round(ape[m].mean(), 2),
                  "coverage": round(((x.yield_t_ha >= x.lo) & (x.yield_t_ha <= x.hi))[m].mean() * 100, 1),
                  "width": round(((x.hi - x.lo) / x.pred * 100)[m].mean(), 1)}
    return r


def main() -> None:
    df = pd.read_csv(PROCESSED / "model_table.csv").dropna(subset=["yield_t_ha"])
    apr = pd.read_csv(PROCESSED / "april_district_season.csv")
    df = df.merge(apr, on=["district", "year"], how="left")
    base = [c for c in T.CANDIDATES if c in df.columns]
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    for name, feats in (("main", base + APRIL_WX + APRIL_NDVI), ("alt", base + APRIL_WX)):
        pred = T.run(df, feats, "past")
        by_year, summary = T.score(pred)
        if name == "main":
            pred.to_csv(OUT / "past_predictions.csv", index=False, float_format="%.4f")
            by_year.to_csv(OUT / "past_by_year.csv", index=False, float_format="%.2f")
            summary.to_csv(OUT / "summary.csv", index=False, float_format="%.2f")
            T.plot_error(by_year, OUT / "error_by_year.png", T.XLABEL["past"])
        res[name] = scores(pred)
    base_pred = pd.read_csv(REPO / "results" / "02_past_only" / "past_predictions.csv")
    res["02_march"] = scores(base_pred)

    # 15 April 2026 forecast
    feats = base + APRIL_WX + APRIL_NDVI
    f26 = pd.read_csv(REPO / "results" / "01_baseline_loyo" / "forecast_2026.csv")
    new = f26[["district", "year", "yield_lag1", "last_area_ha"] + [c for c in base if c != "yield_lag1"]]
    new = new.merge(apr, on=["district", "year"], how="left")
    p = T.fit_predict("xgboost", df, new, feats)
    q = T.conformal_q_past(df, feats)
    out26 = new[["district"]].assign(pred_april=p, lo=p * (1 - q), hi=p * (1 + q),
                                     pred_march=f26.pred.to_numpy())
    out26.to_csv(OUT / "forecast_2026_april.csv", index=False, float_format="%.4f")
    w = new.last_area_ha.to_numpy()
    res["2026_punjab_t_ha"] = {"april": round(float((p * w).sum() / w.sum()), 3),
                               "march": round(float((f26.pred * w).sum() / w.sum()), 3),
                               "q": round(q, 3)}
    (OUT / "summary.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
