"""Phases 6-7: leave-one-year-out models and conformal ranges for district wheat yield.

Models (PLAN.md section 7):
    reference  district average + linear trend, fitted per district on the training years
    linear     trend + linear regression on the trend residual
    rf         trend + random forest on the trend residual
    xgboost    trend + XGBoost on the trend residual (main model)

The ML models learn how far a district-year falls above or below its own trend,
because tree models cannot extrapolate a yield trend by themselves.

Testing: each year is held out in turn. Everything (trend, model, range) is fitted
on the other years only.

Ranges (XGBoost): cross-conformal by year. Inside the training years, each year is
held out once more to collect honest relative errors |y - pred| / pred. The
80% quantile of those errors q gives the range pred * (1 - q) .. pred * (1 + q).

Outputs in --out (default results/):
    loyo_predictions.csv   one row per district, year and model
    loyo_by_year.csv       error per year and model; coverage and width for xgboost
    summary.csv            normal years against 2022
    error_by_year.png      error per year, 2022 highlighted
    ranges_2022.png        2022 ranges against true yield

Run from the repo root:
    python -m src.models.train
    python -m src.models.train --table <csv> --out <dir>    # e.g. synthetic test data
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src.config import PROCESSED, REPO

SHOCK_YEAR = 2022
COVERAGE = 0.80
CANDIDATES = [
    "yield_lag1",
    "rain_novmar_mm", "dry_spell_days", "tmax_mar_c", "heat_days_mar_35", "tmean_febmar_c",
    "ndvi_nov", "ndvi_dec", "ndvi_jan", "ndvi_feb", "ndvi_mar", "ndvi_peak",
]
MODELS = ["reference", "linear", "rf", "xgboost"]
LABELS = {"reference": "Trend reference", "linear": "Linear", "rf": "Random forest", "xgboost": "XGBoost"}
# dataviz reference palette, categorical slots 1-3 in fixed order; reference model in neutral gray
COLORS = {"xgboost": "#257de0", "rf": "#f47230", "linear": "#00b894", "reference": "#8a8a8a"}
TEXT, TEXT2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


def make_model(name: str):
    if name == "linear":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())
    if name == "rf":
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(n_estimators=300, min_samples_leaf=5,
                                                   random_state=0, n_jobs=2))
    return XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
                        colsample_bytree=0.8, random_state=0, n_jobs=2)


def trend(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """Per-district linear trend fitted on `train`, evaluated at `rows`.
    Falls back to the district mean (one training year) or the overall mean (none)."""
    coefs = {}
    for d, g in train.groupby("district"):
        coefs[d] = np.polyfit(g.year, g.yield_t_ha, 1) if g.year.nunique() >= 2 else (0.0, g.yield_t_ha.mean())
    overall = train.yield_t_ha.mean()
    return np.array([np.polyval(coefs[d], y) if d in coefs else overall
                     for d, y in zip(rows.district, rows.year)])


def fit_predict(name: str, train: pd.DataFrame, test: pd.DataFrame, feats: list[str]) -> np.ndarray:
    base = trend(train, test)
    if name == "reference":
        return base
    resid = train.yield_t_ha.to_numpy() - trend(train, train)
    model = make_model(name).fit(train[feats], resid)
    return base + model.predict(test[feats])


def conformal_q(train: pd.DataFrame, feats: list[str]) -> float:
    """80% quantile of relative errors from leave-one-year-out inside the training years."""
    errs = []
    for y in sorted(train.year.unique()):
        inner, held = train[train.year != y], train[train.year == y]
        p = fit_predict("xgboost", inner, held, feats)
        errs.append(np.abs(held.yield_t_ha.to_numpy() - p) / p)
    errs = np.concatenate(errs)
    level = min(1.0, np.ceil((len(errs) + 1) * COVERAGE) / len(errs))
    return float(np.quantile(errs, level, method="higher"))


def run(df: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    rows = []
    for y in sorted(df.year.unique()):
        train, test = df[df.year != y], df[df.year == y]
        q = conformal_q(train, feats)
        for name in MODELS:
            p = fit_predict(name, train, test, feats)
            out = test[["district", "year", "yield_t_ha"]].assign(model=name, pred=p)
            if name == "xgboost":
                out = out.assign(lo=p * (1 - q), hi=p * (1 + q), q=q)
            rows.append(out)
        print(f"  {y}: q={q:.3f}", flush=True)
    return pd.concat(rows, ignore_index=True)


def score(pred: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = pred.assign(ape=lambda d: (d.pred - d.yield_t_ha).abs() / d.yield_t_ha * 100,
                    inside=lambda d: (d.yield_t_ha >= d.lo) & (d.yield_t_ha <= d.hi),
                    width=lambda d: (d.hi - d.lo) / d.pred * 100)
    by_year = p.groupby(["model", "year"]).agg(mape=("ape", "mean"), n=("ape", "size")).reset_index()
    xgb = p[p.model == "xgboost"].groupby("year").agg(coverage=("inside", "mean"),
                                                      width_pct=("width", "mean")).reset_index()
    by_year = by_year.merge(xgb.assign(model="xgboost"), on=["model", "year"], how="left")
    by_year["coverage"] *= 100

    p["period"] = np.where(p.year == SHOCK_YEAR, str(SHOCK_YEAR), "normal years")
    summary = p.groupby(["model", "period"]).agg(mape=("ape", "mean"), n=("ape", "size")).reset_index()
    cov = p[p.model == "xgboost"].groupby("period").agg(coverage=("inside", "mean"),
                                                        width_pct=("width", "mean")).reset_index()
    summary = summary.merge(cov.assign(model="xgboost"), on=["model", "period"], how="left")
    summary["coverage"] *= 100
    return by_year, summary


def style(ax) -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_error(by_year: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    style(ax)
    ax.axvspan(SHOCK_YEAR - 0.4, SHOCK_YEAR + 0.4, color="#f2f2f2", zorder=0)
    ax.text(SHOCK_YEAR, 1.0, f"{SHOCK_YEAR} heatwave", transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", fontsize=9, color=TEXT2)
    for name in MODELS:
        g = by_year[by_year.model == name].sort_values("year")
        ls = "--" if name == "reference" else "-"
        ax.plot(g.year, g.mape, ls, color=COLORS[name], linewidth=2, marker="o", markersize=4,
                label=LABELS[name])
    years = sorted(by_year.year.unique())
    ax.set_xticks(years[::2] if len(years) > 10 else years)
    ax.set_ylabel("Mean absolute % error", color=TEXT, fontsize=10)
    ax.set_title("District wheat yield error by held-out year, Punjab", loc="left",
                 color=TEXT, fontsize=11)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=4, labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_ranges(pred: pd.DataFrame, path: Path) -> None:
    g = pred[(pred.model == "xgboost") & (pred.year == SHOCK_YEAR)].sort_values("yield_t_ha")
    if g.empty:
        return
    inside = (g.yield_t_ha >= g.lo) & (g.yield_t_ha <= g.hi)
    fig, ax = plt.subplots(figsize=(8, 7.5), dpi=150)
    style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    yy = np.arange(len(g))
    ax.hlines(yy, g.lo, g.hi, color="#b6d5f8", linewidth=6, label=f"XGBoost {COVERAGE:.0%} range")
    ax.plot(g.pred, yy, "|", color=COLORS["xgboost"], markersize=10, markeredgewidth=2,
            label="XGBoost forecast")
    ax.plot(g.yield_t_ha[inside], yy[inside.to_numpy()], "o", color=TEXT, markersize=5,
            label="True yield, inside range")
    ax.plot(g.yield_t_ha[~inside], yy[~inside.to_numpy()], "o", mfc="white", mec=TEXT,
            markersize=6, markeredgewidth=1.5, label="True yield, outside range")
    ax.set_yticks(yy, g.district, fontsize=8)
    ax.set_xlabel("Wheat yield (t/ha)", color=TEXT, fontsize=10)
    ax.set_title(f"{SHOCK_YEAR}: forecast ranges against true yield "
                 f"({inside.mean():.0%} of districts inside)", loc="left", color=TEXT, fontsize=11)
    ax.legend(frameon=False, fontsize=8.5, loc="lower right", labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", type=Path, default=PROCESSED / "model_table.csv")
    ap.add_argument("--out", type=Path, default=REPO / "results")
    a = ap.parse_args()

    df = pd.read_csv(a.table).dropna(subset=["yield_t_ha"])
    feats = [c for c in CANDIDATES if c in df.columns]
    missing = [c for c in CANDIDATES if c not in df.columns]
    print(f"{a.table.name}: {len(df)} rows, {df.year.nunique()} years, {df.district.nunique()} districts")
    print(f"features ({len(feats)}): {', '.join(feats)}")
    if missing:
        print(f"not in table: {', '.join(missing)}")

    pred = run(df, feats)
    by_year, summary = score(pred)

    a.out.mkdir(parents=True, exist_ok=True)
    pred.to_csv(a.out / "loyo_predictions.csv", index=False, float_format="%.4f")
    by_year.to_csv(a.out / "loyo_by_year.csv", index=False, float_format="%.2f")
    summary.to_csv(a.out / "summary.csv", index=False, float_format="%.2f")
    plot_error(by_year, a.out / "error_by_year.png")
    plot_ranges(pred, a.out / "ranges_2022.png")

    print("\n" + summary.round(1).to_string(index=False))
    s = summary[summary.model == "xgboost"].set_index("period")
    if str(SHOCK_YEAR) in s.index:
        print(f"\nXGBoost: normal-year error {s.loc['normal years', 'mape']:.1f}%, "
              f"{SHOCK_YEAR} error {s.loc[str(SHOCK_YEAR), 'mape']:.1f}%, "
              f"coverage {s.loc['normal years', 'coverage']:.0f}% normal / "
              f"{s.loc[str(SHOCK_YEAR), 'coverage']:.0f}% in {SHOCK_YEAR}")
    print(f"written to {a.out}")


if __name__ == "__main__":
    main()
