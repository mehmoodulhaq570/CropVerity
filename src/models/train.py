"""Phases 6-7: leave-one-year-out models and conformal ranges for district wheat yield.

Models (PLAN.md section 7):
    reference  district average + linear trend, fitted per district on the training years
    linear     trend + linear regression on the trend residual
    rf         trend + random forest on the trend residual
    xgboost    trend + XGBoost on the trend residual (main model)

The ML models learn how far a district-year falls above or below its own trend,
because tree models cannot extrapolate a yield trend by themselves.

Testing, two schemes (--scheme):
    loyo  each year is held out in turn; trend, model and range are fitted on all other
          years (also later ones). Secondary check.
    past  forecast as it would have been made at the time: test year y uses only years
          before y (expanding window), test years FIRST_TEST..last. Main scheme from Part 2.

Ranges (XGBoost), 80%: relative errors |y - pred| / pred are collected inside the
training years, and their 80% quantile q gives pred * (1 - q) .. pred * (1 + q).
    loyo  each training year held out once more (cross-conformal by year).
    past  each training year from FIRST_CAL on is forecast from the years before it, so
          the errors are true forecast errors (trend extrapolated one year ahead).

Outputs in --out (default results/01_baseline_loyo or results/02_past_only), prefix = scheme:
    <scheme>_predictions.csv   one row per district, year and model
    <scheme>_by_year.csv       error per year and model; coverage and width for xgboost
    summary.csv                normal years against 2022
    error_by_year.png          error per year, 2022 highlighted
    ranges_2022.png            2022 ranges against true yield

Run from the repo root:
    python -m src.models.train                    # loyo
    python -m src.models.train --scheme past      # past-only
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
FIRST_CAL = 2013   # past scheme: first year whose forecast error is used for ranges (5 years before it)
FIRST_TEST = 2015  # past scheme: first test year (calibration errors from 2013 and 2014)
RESULTS = {"loyo": REPO / "results" / "01_baseline_loyo", "past": REPO / "results" / "02_past_only"}
XLABEL = {"loyo": "Held-out year", "past": "Forecast year (trained on earlier years only)"}
CANDIDATES = [
    "yield_lag1",
    "rain_novmar_mm", "dry_spell_days", "tmax_mar_c", "heat_days_mar_35", "tmean_febmar_c",
    "ndvi_nov", "ndvi_dec", "ndvi_jan", "ndvi_feb", "ndvi_mar", "ndvi_peak",
]
MODELS = ["reference", "linear", "rf", "xgboost"]
LABELS = {"reference": "Trend reference", "linear": "Linear", "rf": "Random forest", "xgboost": "XGBoost"}
# Chart style taken from the Solar FYP paper figures (Project 1/experiment/figures.py):
# serif font, bold 16 pt titles, bold 14 pt axis labels, 13 pt ticks, default matplotlib
# colours, dashed grid, 300 dpi.
TITLE, LABEL, TICK, LEGEND = 16, 14, 13, 12
plt.rcParams.update({"font.family": "serif", "font.size": 13, "savefig.dpi": 300,
                     "savefig.bbox": "tight"})
COLORS = {"xgboost": "#1f77b4", "rf": "#ff7f0e", "linear": "#9467bd", "reference": "#7f7f7f"}
C_RANGE, BAD = "#aec7e8", "#d62728"
TEXT, TEXT2 = "black", "#444444"


# Model options (Phase 13). The defaults reproduce the first baseline (01_baseline_loyo).
#   trend      "district": own linear trend per district
#              "pooled":   one Punjab-wide slope, own level per district
#   anomaly    inputs minus the district's mean over the training years
#   lag_resid  last year's yield as its gap from the trend (instead of the raw yield)
#   xgb        "base" (300 trees, depth 3) or "small" (150 trees, depth 2, min_child_weight 5)
#   damp       share of the ML correction added to the trend (1 = all of it)
OPTS = {"trend": "district", "anomaly": False, "lag_resid": False, "xgb": "base", "damp": 1.0}


def make_model(name: str):
    if name == "linear":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())
    if name == "rf":
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(n_estimators=300, min_samples_leaf=5,
                                                   random_state=0, n_jobs=2))
    if OPTS["xgb"] == "small":
        return XGBRegressor(n_estimators=150, max_depth=2, min_child_weight=5, learning_rate=0.05,
                            subsample=0.8, colsample_bytree=0.8, random_state=0, n_jobs=2)
    return XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
                        colsample_bytree=0.8, random_state=0, n_jobs=2)


def trend(train: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """Linear trend fitted on `train`, evaluated at `rows` (district, year).
    district: own slope per district; falls back to the district mean (one training year).
    pooled: one slope for all districts, own level per district.
    Districts not in `train` get the overall mean."""
    overall = train.yield_t_ha.mean()
    if OPTS["trend"] == "pooled":
        g = train.groupby("district")
        dy, dt = train.yield_t_ha - g.yield_t_ha.transform("mean"), train.year - g.year.transform("mean")
        slope = float((dy * dt).sum() / (dt * dt).sum())
        m = g[["yield_t_ha", "year"]].mean()
        coefs = {d: (slope, r.yield_t_ha - slope * r.year) for d, r in m.iterrows()}
    else:
        coefs = {}
        for d, g in train.groupby("district"):
            coefs[d] = np.polyfit(g.year, g.yield_t_ha, 1) if g.year.nunique() >= 2 else (0.0, g.yield_t_ha.mean())
    return np.array([np.polyval(coefs[d], y) if d in coefs else overall
                     for d, y in zip(rows.district, rows.year)])


def model_inputs(train: pd.DataFrame, rows: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """Inputs for `rows`, built from `train` only (anomalies, lagged trend gap)."""
    X = rows[feats].copy()
    if OPTS["lag_resid"] and "yield_lag1" in feats:
        X["yield_lag1"] = rows.yield_lag1.to_numpy() - trend(train, rows.assign(year=rows.year - 1))
    if OPTS["anomaly"]:
        cols = [c for c in feats if c != "yield_lag1"]
        means = train.groupby("district")[cols].mean()
        m = means.reindex(rows.district).fillna(train[cols].mean())
        X[cols] = X[cols].to_numpy() - m.to_numpy()
    return X


def fit_predict(name: str, train: pd.DataFrame, test: pd.DataFrame, feats: list[str]) -> np.ndarray:
    base = trend(train, test)
    if name == "reference":
        return base
    resid = train.yield_t_ha.to_numpy() - trend(train, train)
    model = make_model(name).fit(model_inputs(train, train, feats), resid)
    return base + OPTS["damp"] * model.predict(model_inputs(train, test, feats))


def conformal_q(train: pd.DataFrame, feats: list[str]) -> float:
    """80% quantile of relative errors from leave-one-year-out inside the training years."""
    errs = []
    for y in sorted(train.year.unique()):
        inner, held = train[train.year != y], train[train.year == y]
        p = fit_predict("xgboost", inner, held, feats)
        errs.append(np.abs(held.yield_t_ha.to_numpy() - p) / p)
    return quantile_q(np.concatenate(errs))


def quantile_q(errs: np.ndarray) -> float:
    level = min(1.0, np.ceil((len(errs) + 1) * COVERAGE) / len(errs))
    return float(np.quantile(errs, level, method="higher"))


def conformal_q_past(train: pd.DataFrame, feats: list[str]) -> float:
    """80% quantile of relative errors from forecasting each training year >= FIRST_CAL
    using only the years before it."""
    errs = []
    for y in sorted(train.year.unique()):
        if y < FIRST_CAL:
            continue
        inner, held = train[train.year < y], train[train.year == y]
        p = fit_predict("xgboost", inner, held, feats)
        errs.append(np.abs(held.yield_t_ha.to_numpy() - p) / p)
    return quantile_q(np.concatenate(errs))


def run(df: pd.DataFrame, feats: list[str], scheme: str = "loyo") -> pd.DataFrame:
    rows = []
    for y in sorted(df.year.unique()):
        if scheme == "past":
            if y < FIRST_TEST:
                continue
            train, test = df[df.year < y], df[df.year == y]
            q = conformal_q_past(train, feats)
        else:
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


def style(ax, title=None, xlabel=None, ylabel=None, tick=TICK) -> None:
    if title is not None:
        ax.set_title(title, fontsize=TITLE, fontweight="bold")
    if xlabel is not None:
        ax.set_xlabel(xlabel, fontsize=LABEL, fontweight="bold")
    if ylabel is not None:
        ax.set_ylabel(ylabel, fontsize=LABEL, fontweight="bold")
    ax.tick_params(axis="both", labelsize=tick)
    ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)


def plot_error(by_year: pd.DataFrame, path: Path, xlabel: str = XLABEL["loyo"]) -> None:
    fig, ax = plt.subplots(figsize=(12, 6))
    style(ax, title="District Wheat Yield Error by Year, Punjab",
          xlabel=xlabel, ylabel="Mean absolute error (%)")
    ax.axvspan(SHOCK_YEAR - 0.4, SHOCK_YEAR + 0.4, color="#eeeeee", zorder=0)
    ax.text(SHOCK_YEAR, 0.98, f"{SHOCK_YEAR}\nheatwave", transform=ax.get_xaxis_transform(),
            ha="center", va="top", fontsize=12, color=TEXT2)
    for name in MODELS:
        g = by_year[by_year.model == name].sort_values("year")
        ls = "--" if name == "reference" else "-"
        ax.plot(g.year, g.mape, ls, color=COLORS[name], lw=1.8, marker="o", ms=5,
                label=LABELS[name])
    years = sorted(by_year.year.unique())
    ax.set_xticks(years[::2] if len(years) > 10 else years)
    ax.set_ylim(bottom=0)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=4, fontsize=LEGEND, frameon=False,
               bbox_to_anchor=(0.5, 1.07))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_ranges(pred: pd.DataFrame, path: Path) -> None:
    g = pred[(pred.model == "xgboost") & (pred.year == SHOCK_YEAR)].sort_values("yield_t_ha")
    if g.empty:
        return
    inside = (g.yield_t_ha >= g.lo) & (g.yield_t_ha <= g.hi)
    fig, ax = plt.subplots(figsize=(11, 12))
    style(ax, title=f"{SHOCK_YEAR}: Forecast Ranges against True Yield "
                    f"({inside.mean():.0%} of Districts Inside)",
          xlabel="Wheat yield (t/ha)", tick=12)
    yy = np.arange(len(g))
    ax.hlines(yy, g.lo, g.hi, color=C_RANGE, linewidth=7, label=f"XGBoost {COVERAGE:.0%} range")
    ax.plot(g.pred, yy, "|", color=COLORS["xgboost"], markersize=12, markeredgewidth=2.2,
            label="XGBoost forecast")
    ax.plot(g.yield_t_ha[inside], yy[inside.to_numpy()], "o", color=TEXT, markersize=5,
            label="True yield, inside range")
    ax.plot(g.yield_t_ha[~inside], yy[~inside.to_numpy()], "o", mfc="white", mec=TEXT,
            markersize=6, markeredgewidth=1.5, label="True yield, outside range")
    ax.set_yticks(yy, g.district, fontsize=12, fontweight="bold")
    ax.set_ylim(-0.8, len(g) - 0.2)
    ax.legend(fontsize=LEGEND, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", type=Path, default=PROCESSED / "model_table.csv")
    ap.add_argument("--scheme", choices=["loyo", "past"], default="loyo")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    a.out = a.out or RESULTS[a.scheme]

    df = pd.read_csv(a.table).dropna(subset=["yield_t_ha"])
    feats = [c for c in CANDIDATES if c in df.columns]
    missing = [c for c in CANDIDATES if c not in df.columns]
    print(f"{a.table.name}: {len(df)} rows, {df.year.nunique()} years, {df.district.nunique()} districts")
    print(f"features ({len(feats)}): {', '.join(feats)}")
    if missing:
        print(f"not in table: {', '.join(missing)}")

    pred = run(df, feats, a.scheme)
    by_year, summary = score(pred)

    a.out.mkdir(parents=True, exist_ok=True)
    pred.to_csv(a.out / f"{a.scheme}_predictions.csv", index=False, float_format="%.4f")
    by_year.to_csv(a.out / f"{a.scheme}_by_year.csv", index=False, float_format="%.2f")
    summary.to_csv(a.out / "summary.csv", index=False, float_format="%.2f")
    plot_error(by_year, a.out / "error_by_year.png", XLABEL[a.scheme])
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
