"""Phase 13: try model variants under past-only testing, pick one without peeking at the
confirm years.

Rule (fixed before running): choose the variant with the lowest XGBoost error on the
dev years 2015-2020 among those whose 80% range coverage on the dev years is at least
75%. Then report it on the confirm years 2021-2025, which played no part in the choice.
Every variant tried is written to variants.csv.

Run from the repo root:
    python -m src.models.select_variants          # about 10 minutes
Output: results/03_model_variants/variants.csv
"""

import pandas as pd

import src.models.train as T
from src.config import PROCESSED, REPO

OUT = REPO / "results" / "03_model_variants"
DEV, CONFIRM = range(2015, 2021), range(2021, 2026)
BASE = {"trend": "district", "anomaly": False, "lag_resid": False, "xgb": "base", "damp": 1.0}
VARIANTS = {
    "v0 baseline": {},
    "v1 pooled trend": {"trend": "pooled"},
    "v2 anomaly inputs": {"anomaly": True},
    "v3 lag as trend gap": {"lag_resid": True},
    "v4 v1+v2+v3": {"trend": "pooled", "anomaly": True, "lag_resid": True},
    "v5 v4 + small xgb": {"trend": "pooled", "anomaly": True, "lag_resid": True, "xgb": "small"},
    "v6 v5 + damp 0.5": {"trend": "pooled", "anomaly": True, "lag_resid": True, "xgb": "small", "damp": 0.5},
    "v7 pooled + small + damp 0.5": {"trend": "pooled", "xgb": "small", "damp": 0.5},
}


def scores(pred: pd.DataFrame, years) -> dict:
    p = pred[pred.year.isin(years)]
    ape = (p.pred - p.yield_t_ha).abs() / p.yield_t_ha * 100
    x = p[p.model == "xgboost"]
    return {"xgb": ape[p.model == "xgboost"].mean(), "trend": ape[p.model == "reference"].mean(),
            "coverage": ((x.yield_t_ha >= x.lo) & (x.yield_t_ha <= x.hi)).mean() * 100,
            "width": ((x.hi - x.lo) / x.pred * 100).mean()}


def main() -> None:
    df = pd.read_csv(PROCESSED / "model_table.csv").dropna(subset=["yield_t_ha"])
    feats = [c for c in T.CANDIDATES if c in df.columns]
    T.MODELS = ["reference", "xgboost"]
    rows = []
    for name, opts in VARIANTS.items():
        T.OPTS.update(BASE | opts)
        print(name, flush=True)
        pred = T.run(df, feats, "past")
        r = {"variant": name}
        for tag, yrs in (("dev", DEV), ("confirm", CONFIRM), ("all", range(2015, 2026))):
            r |= {f"{tag}_{k}": v for k, v in scores(pred, yrs).items()}
        rows.append(r)
        print(f"   dev xgb {r['dev_xgb']:.2f} cov {r['dev_coverage']:.0f} | "
              f"confirm xgb {r['confirm_xgb']:.2f} cov {r['confirm_coverage']:.0f}", flush=True)
    t = pd.DataFrame(rows)
    ok = t[t.dev_coverage >= 75]
    t["chosen"] = t.variant == ok.loc[ok.dev_xgb.idxmin(), "variant"]
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "variants.csv", index=False, float_format="%.2f")
    print("\n" + t[["variant", "dev_xgb", "dev_coverage", "confirm_xgb", "confirm_coverage",
                    "all_xgb", "all_trend", "all_coverage", "all_width", "chosen"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
