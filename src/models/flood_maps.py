"""Step B (flood maps): satellite flood water from MODIS (src.features.flood) as a test of
flood damage and as a model input, tested past-only like 02.

1. Check: satellite `excess_water` (cropland under water in Aug-Sep above the district's
   earlier median, % points) against the hand-made list data/floods_district.csv.
2. Effect: all seasons 2011-2025 pooled. Yield against the past-only district trend, minus
   the season's Punjab mean (so whole-season swings cancel). Flooded (excess_water >= 2
   points, fixed before looking at yields) against the rest; permutation test that
   shuffles flood labels within each season. Run 02 error and range coverage by group.
3. Input: 02 model plus excess_water (main) or plus a flooded 0/1 flag (alt).
   Choose on 2015-2020, check on 2021-2025.
4. 2026: districts flooded in the 2025 monsoon and the 31 March forecast against trend.

Outputs in results/08_flood_maps/.
Run from the repo root (about 8 minutes):
    python -m src.models.flood_maps
"""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import src.models.train as T
from src.config import PROCESSED, REPO
from src.models.train import COLORS, LEGEND, style

OUT = REPO / "results" / "08_flood_maps"
CUT = 2.0                     # % points of extra cropland water = flooded
DEV, CHECK = range(2015, 2021), range(2021, 2026)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(PROCESSED / "model_table.csv").dropna(subset=["yield_t_ha"])
    fl = pd.read_csv(PROCESSED / "flood_district_monsoon.csv")[["district", "season", "water_share", "excess_water"]]
    fl = fl.rename(columns={"season": "year"})
    fl["flooded_sat"] = (fl.excess_water >= CUT).astype(int)
    fl.loc[fl.excess_water.isna(), "flooded_sat"] = np.nan
    df = df.merge(fl, on=["district", "year"], how="left")
    return df, fl


def check_list(fl: pd.DataFrame) -> pd.DataFrame:
    h = pd.read_csv(REPO / "data" / "floods_district.csv")
    h = h.sort_values("level").drop_duplicates(["season", "district"])  # "major" before "minor"
    m = fl.merge(h[["season", "district", "level"]].rename(columns={"season": "year"}),
                 on=["district", "year"], how="left")
    m = m[m.excess_water.notna()]
    m["level"] = m.level.fillna("not on list")
    t = m.groupby("level").agg(n=("excess_water", "size"), mean_excess=("excess_water", "mean"),
                               median_excess=("excess_water", "median"),
                               share_flooded_sat=("flooded_sat", "mean")).reset_index()
    t["share_flooded_sat"] *= 100
    return t, m


def trend_gaps(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for y in range(2011, df.year.max() + 1):
        tr, te = df[df.year < y], df[df.year == y]
        tg = T.fit_predict("reference", tr, te, [])
        rows.append(te[["district", "year", "excess_water", "flooded_sat"]].assign(
            trend_gap=(te.yield_t_ha.to_numpy() - tg) / tg * 100))
    g = pd.concat(rows, ignore_index=True)
    g["gap_in_season"] = g.trend_gap - g.groupby("year").trend_gap.transform("mean")
    return g


def effect(g: pd.DataFrame, p02: pd.DataFrame) -> dict:
    g = g.dropna(subset=["excess_water"])
    a, b = g[g.flooded_sat == 1].gap_in_season, g[g.flooded_sat == 0].gap_in_season
    diff = a.mean() - b.mean()
    rng = np.random.default_rng(0)
    perm = []
    for _ in range(5000):
        lab = g.groupby("year").flooded_sat.transform(lambda s: rng.permutation(s.to_numpy()))
        perm.append(g.gap_in_season[lab == 1].mean() - g.gap_in_season[lab == 0].mean())
    rho, prho = spearmanr(g.excess_water, g.gap_in_season)
    x = p02[p02.model == "xgboost"].merge(g[["district", "year", "flooded_sat"]], on=["district", "year"])
    x["ape"] = (x.pred - x.yield_t_ha).abs() / x.yield_t_ha * 100
    x["signed"] = (x.yield_t_ha - x.pred) / x.pred * 100
    x["inside"] = (x.yield_t_ha >= x.lo) & (x.yield_t_ha <= x.hi)
    by = x.groupby("flooded_sat").agg(n=("ape", "size"), error=("ape", "mean"), signed=("signed", "mean"),
                                      coverage=("inside", "mean")).round(3)
    return {"n_flooded": int(len(a)), "n_others": int(len(b)),
            "gap_flooded": round(a.mean(), 2), "gap_others": round(b.mean(), 2),
            "difference": round(diff, 2), "p_perm_within_season": float((np.abs(perm) >= abs(diff)).mean()),
            "spearman_excess_vs_gap": round(float(rho), 3), "p_spearman": round(float(prho), 4),
            "run02_2015_2025_by_flooded": {
                ("flooded" if k == 1 else "others"): {"n": int(r.n), "error": round(r.error, 2),
                                                      "yield_vs_forecast": round(r.signed, 2),
                                                      "coverage": round(r.coverage * 100, 1)}
                for k, r in by.iterrows()}}


def scores(pred: pd.DataFrame) -> dict:
    x = pred[pred.model == "xgboost"]
    ape = (x.pred - x.yield_t_ha).abs() / x.yield_t_ha * 100
    inside = (x.yield_t_ha >= x.lo) & (x.yield_t_ha <= x.hi)
    r = {}
    for tag, yrs in (("2015-2025", range(2015, 2026)), ("2015-2020", DEV), ("2021-2025", CHECK)):
        m = x.year.isin(yrs)
        r[tag] = {"error": round(ape[m].mean(), 2), "coverage": round(inside[m].mean() * 100, 1),
                  "width": round(((x.hi - x.lo) / x.pred * 100)[m].mean(), 1)}
    return r


def plot(m: pd.DataFrame, g: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    order = ["major", "minor", "not on list"]
    ax = axes[0]
    data = [m[m.level == lv].excess_water for lv in order]
    ax.boxplot(data, tick_labels=[f"{lv}\n(n = {len(d)})" for lv, d in zip(order, data)], widths=0.5,
               medianprops={"color": "black"}, flierprops={"markersize": 4})
    ax.axhline(CUT, color="black", linestyle="--", linewidth=1)
    style(ax, "(a) Satellite Water Against Flood List", "Hand-made flood list", "Extra cropland water (% points)")
    ax = axes[1]
    gg = g.dropna(subset=["excess_water"])
    for k, c, lab in ((0, COLORS["reference"], "Other districts"), (1, COLORS["xgboost"], "Flooded (satellite)")):
        s = gg[gg.flooded_sat == k]
        ax.scatter(s.excess_water, s.gap_in_season, s=18 if k == 0 else 36, color=c, alpha=0.6 if k == 0 else 0.9,
                   edgecolor="black" if k == 1 else "none", linewidth=0.5, label=lab)
    n_out = int((gg.gap_in_season.abs() > 40).sum())
    ax.set_ylim(-40, 40)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.axvline(CUT, color="black", linestyle="--", linewidth=1)
    style(ax, "(b) Yield After Flooded Monsoons", "Extra cropland water (% points)",
          "Yield vs trend, minus season mean (%)")
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=LEGEND, bbox_to_anchor=(0.5, 1.04))
    fig.text(0.5, -0.08, f"Seasons 2011-2025. Flooded = at least {CUT:g} % points more cropland under water "
             "in Aug-Sep than the district's earlier median (MODIS MOD09A1).\n"
             f"Panel (b) cut at +/-40%; {n_out} points outside (none flooded).", ha="center", fontsize=12)
    fig.savefig(OUT / "flood_maps.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df, fl = load()
    res = {"cut_points": CUT}
    lst, m = check_list(fl)
    lst.to_csv(OUT / "check_against_list.csv", index=False, float_format="%.2f")
    res["check_against_list"] = lst.round(2).to_dict("records")
    g = trend_gaps(df)
    g.to_csv(OUT / "flood_vs_yield.csv", index=False, float_format="%.3f")
    p02 = pd.read_csv(REPO / "results" / "02_past_only" / "past_predictions.csv")
    res["effect_2011_2025"] = effect(g, p02)
    plot(m, g)

    base = [c for c in T.CANDIDATES if c in df.columns]
    for name, feats in (("main", base + ["excess_water"]), ("alt", base + ["flooded_sat"])):
        pred = T.run(df, feats, "past")
        res[name] = scores(pred)
        if name == "main":
            by_year, summary = T.score(pred)
            pred.to_csv(OUT / "past_predictions.csv", index=False, float_format="%.4f")
            by_year.to_csv(OUT / "past_by_year.csv", index=False, float_format="%.2f")
            summary.to_csv(OUT / "summary.csv", index=False, float_format="%.2f")
    res["02"] = scores(p02)
    res["chosen_on_2015_2020"] = min(("02", "main", "alt"), key=lambda k: res[k]["2015-2020"]["error"])

    # 2026: flooded in the 2025 monsoon
    f26 = pd.read_csv(REPO / "results" / "01_baseline_loyo" / "forecast_2026.csv")
    f26 = f26.merge(fl[fl.year == 2026][["district", "excess_water", "flooded_sat"]], on="district", how="left")
    f26["trend"] = T.fit_predict("reference", df, f26, [])
    f26["forecast_vs_trend"] = (f26.pred - f26.trend) / f26.trend * 100
    t26 = f26[["district", "excess_water", "flooded_sat", "pred", "trend", "forecast_vs_trend"]].sort_values(
        "excess_water", ascending=False)
    t26.to_csv(OUT / "flooded_2026.csv", index=False, float_format="%.3f")
    res["2026"] = {"flooded": t26[t26.flooded_sat == 1].district.tolist(),
                   "forecast_vs_trend_flooded": round(t26[t26.flooded_sat == 1].forecast_vs_trend.mean(), 2),
                   "forecast_vs_trend_others": round(t26[t26.flooded_sat == 0].forecast_vs_trend.mean(), 2)}
    (OUT / "summary.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
