"""Compare two result runs on the years they share.

Reads <run>/<scheme>_predictions.csv from each run folder and writes, into the second
run's folder, compare_<name>.csv: error per model, and coverage and range width for
XGBoost, for each run, overall and per year.

Run from the repo root:
    python -m src.models.compare_runs                       # 01_baseline_loyo vs 02_past_only
    python -m src.models.compare_runs --a <dir> --b <dir>
"""

import argparse
from pathlib import Path

import pandas as pd

from src.config import REPO

RES = REPO / "results"


def load(run: Path) -> pd.DataFrame:
    f = next(run.glob("*_predictions.csv"))
    p = pd.read_csv(f)
    return p.assign(ape=(p.pred - p.yield_t_ha).abs() / p.yield_t_ha * 100,
                    inside=(p.yield_t_ha >= p.lo) & (p.yield_t_ha <= p.hi),
                    width=(p.hi - p.lo) / p.pred * 100)


def table(p: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    err = p.groupby(by + ["model"]).ape.mean().unstack("model")
    x = p[p.model == "xgboost"].groupby(by).agg(coverage=("inside", "mean"), width=("width", "mean"))
    x["coverage"] *= 100
    return err.join(x)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=Path, default=RES / "01_baseline_loyo")
    ap.add_argument("--b", type=Path, default=RES / "02_past_only")
    a = ap.parse_args()

    pa, pb = load(a.a), load(a.b)
    years = sorted(set(pa.year) & set(pb.year))
    rows = []
    for name, p in ((a.a.name, pa), (a.b.name, pb)):
        p = p[p.year.isin(years)].assign(run=name, period="all")
        rows.append(table(p, ["run", "period"]))
        rows.append(table(p.assign(period=p.year.astype(str)), ["run", "period"]))
    out = pd.concat(rows).reset_index()
    path = a.b / f"compare_{a.a.name}.csv"
    out.to_csv(path, index=False, float_format="%.2f")
    print(f"years {years[0]}-{years[-1]}\n")
    print(out[out.period == "all"].round(1).to_string(index=False))
    print("\nper year (xgboost error / coverage):")
    w = out[out.period != "all"].pivot(index="period", columns="run", values=["xgboost", "coverage"])
    print(w.round(1).to_string())
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
