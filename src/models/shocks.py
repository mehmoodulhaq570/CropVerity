"""Phases 10-12: unusual-season flag, ranges that widen with it, floods and green-up.

All past-only: a forecast for season y uses only seasons before y, and so do its score,
its flag thresholds and its range calibration. Main model = XGBoost as in 02_past_only.

Phase 10 (results/04_unusual_flag)
    Score per district-season: how far this season's inputs are from the district's own
    earlier seasons. Each input becomes z = (value - district past mean) / pooled past SD
    (SD of district anomalies over all districts, more stable than one district's SD),
    capped at 4. Components: rain, dry spells, March max temp, March heat days,
    Feb-Mar mean temp, NDVI peak, mean of the monthly NDVI z's. Score = root mean square.
    Flag: green below the 75th percentile of earlier seasons' scores, amber up to the
    95th, red above.
    Test: does a higher score go with a bigger error (2015-2025)?

Phase 11 (results/05_adaptive_ranges)
    Normalized conformal ranges. On the calibration seasons (2013 to y-1, each forecast
    from the seasons before it) fit relative error = c0 + c1 * score (c1 >= 0), so
    sigma = c0 + c1 * score. The 80% quantile q of error / sigma gives the range
    pred * (1 -+ q * sigma). If score does not explain error, c1 = 0 and the ranges equal
    02_past_only.

Phase 12 (results/06_floods_greenup)
    Flood table data/floods_district.csv (flood in Jul-Sep, next wheat season).
    Green-up day from src.features.greenup, as the gap from the district's earlier seasons.
    Tests: yield against trend and model error, flooded against other districts in the same
    season; green-up gap against error; two extra inputs (green-up gap, flood last monsoon)
    tried with the Phase 13 rule (choose on 2015-2020, check on 2021-2025).

Run from the repo root (about 3 minutes):
    python -m src.models.shocks
"""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import src.models.train as T
from src.config import PROCESSED, REPO
from src.models.train import BAD, COLORS, COVERAGE, LEGEND, style

RES = REPO / "results"
OUT10, OUT11, OUT12 = RES / "04_unusual_flag", RES / "05_adaptive_ranges", RES / "06_floods_greenup"
WEATHER = ["rain_novmar_mm", "dry_spell_days", "tmax_mar_c", "heat_days_mar_35", "tmean_febmar_c"]
NDVI_M = ["ndvi_nov", "ndvi_dec", "ndvi_jan", "ndvi_feb", "ndvi_mar"]
NICE = {"rain_novmar_mm": "rain", "dry_spell_days": "dry spells", "tmax_mar_c": "March max temp",
        "heat_days_mar_35": "March heat days", "tmean_febmar_c": "Feb-Mar temp",
        "ndvi_peak": "NDVI peak", "ndvi_months": "NDVI Nov-Mar"}
FIRST_SCORE, FIRST_CAL, FIRST_TEST = 2011, 2013, 2015
DEV, CHECK = range(2015, 2021), range(2021, 2026)
AMBER_Z, RED_Z = 2.0, 3.0
MIN_GROUP = 30   # fewest calibration rows for a group quantile
FLAG_COLOR = {"green": "#2ca02c", "amber": "#ff7f0e", "red": BAD}


# ---------------------------------------------------------------- data
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(PROCESSED / "model_table.csv").dropna(subset=["yield_t_ha"])
    f26 = pd.read_csv(RES / "01_baseline_loyo" / "forecast_2026.csv")
    new = f26[["district", "year", "yield_lag1"] + WEATHER + NDVI_M + ["ndvi_peak"]].assign(yield_t_ha=np.nan)
    g = pd.read_csv(PROCESSED / "greenup_district_season.csv")[["district", "year", "greenup_day"]]
    allx = pd.concat([df, new], ignore_index=True).merge(g, on=["district", "year"], how="left")
    # green-up gap from the district's earlier seasons (past-only by construction)
    allx = allx.sort_values(["district", "year"])
    allx["greenup_gap"] = allx.greenup_day - allx.groupby("district").greenup_day.transform(
        lambda s: s.shift(1).expanding(min_periods=3).mean())
    fl = pd.read_csv(REPO / "data" / "floods_district.csv")
    major = fl[fl.level == "major"][["season", "district"]].assign(flood_major=1)
    anyf = fl[["season", "district"]].drop_duplicates().assign(flood_any=1)
    allx = (allx.merge(major.rename(columns={"season": "year"}), on=["district", "year"], how="left")
                .merge(anyf.rename(columns={"season": "year"}), on=["district", "year"], how="left"))
    allx[["flood_major", "flood_any"]] = allx[["flood_major", "flood_any"]].fillna(0).astype(int)
    allx = allx.reset_index(drop=True)
    return allx[allx.yield_t_ha.notna()].copy(), allx[allx.year == 2026].copy()


# ---------------------------------------------------------------- phase 10
def scores(allx: pd.DataFrame) -> pd.DataFrame:
    feats = WEATHER + ["ndvi_peak"] + NDVI_M
    rows = []
    for y in sorted(allx.year.unique()):
        if y < FIRST_SCORE:
            continue
        hist, cur = allx[allx.year < y], allx[allx.year == y]
        mean_d = hist.groupby("district")[feats].mean()
        anom = hist[feats] - mean_d.reindex(hist.district).to_numpy()
        sd = anom.std()
        z = (cur[feats] - mean_d.reindex(cur.district).to_numpy()) / sd.to_numpy()
        z = z.clip(-4, 4)
        comp = z[WEATHER + ["ndvi_peak"]].assign(ndvi_months=z[NDVI_M].mean(axis=1))
        top = comp.abs().idxmax(axis=1)
        sign = [comp.loc[i, t] for i, t in zip(comp.index, top)]
        rows.append(pd.DataFrame({"district": cur.district, "year": y,
                                  "score": comp.abs().max(axis=1),               # version B (main)
                                  "score_rms": np.sqrt((comp ** 2).mean(axis=1)),  # version A (first try)
                                  "top_input": [NICE[t] for t in top],
                                  "top_z": np.round(sign, 2)}))
    sc = pd.concat(rows, ignore_index=True)
    # version B flag: most unusual input within 2 SD of the district's normal = green,
    # 2-3 SD = amber, beyond 3 SD = red. Fixed cut-offs, so no drift as history grows.
    sc["flag"] = np.where(sc.score >= RED_Z, "red", np.where(sc.score >= AMBER_Z, "amber", "green"))
    return sc


def one_ahead(df: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """XGBoost and trend forecasts for each season >= FIRST_CAL from the seasons before it."""
    rows = []
    for y in range(FIRST_CAL, df.year.max() + 1):
        tr, te = df[df.year < y], df[df.year == y]
        rows.append(te[["district", "year", "yield_t_ha", "flood_major", "flood_any", "greenup_gap"]].assign(
            pred=T.fit_predict("xgboost", tr, te, feats),
            trend=T.fit_predict("reference", tr, te, feats)))
    p = pd.concat(rows, ignore_index=True)
    p["err"] = (p.yield_t_ha - p.pred) / p.pred          # signed, + = yield above forecast
    p["rel"] = p.err.abs()
    p["trend_gap"] = (p.yield_t_ha - p.trend) / p.trend  # yield against trend
    return p


def phase10(p: pd.DataFrame, sc: pd.DataFrame) -> dict:
    OUT10.mkdir(parents=True, exist_ok=True)
    sc.to_csv(OUT10 / "scores.csv", index=False, float_format="%.3f")
    t = p[p.year >= FIRST_TEST].merge(sc, on=["district", "year"])
    rho, pv = spearmanr(t.score, t.rel)
    rho_a, pv_a = spearmanr(t.score_rms, t.rel)
    by_flag = t.groupby("flag").agg(n=("rel", "size"), error=("rel", "mean"), score=("score", "mean"))
    by_flag["error"] *= 100
    by_year = t.groupby("year").agg(score=("score", "mean"), error=("rel", "mean"),
                                    red=("flag", lambda f: (f == "red").sum()),
                                    amber=("flag", lambda f: (f == "amber").sum()))
    by_year["error"] *= 100
    yr_rho, yr_p = spearmanr(by_year.score, by_year.error)
    t["score_group"] = pd.qcut(t.score, 3, labels=["low", "middle", "high"])
    by_group = t.groupby("score_group", observed=True).rel.mean() * 100
    by_flag.round(2).to_csv(OUT10 / "error_by_flag.csv")
    by_year.round(2).to_csv(OUT10 / "error_by_year.csv")
    drivers = t[t.flag == "red"].groupby("top_input").size().sort_values(ascending=False)
    res = {"versionA_rms_rho_district": round(rho_a, 3), "versionA_p": float(f"{pv_a:.2g}"),
           "rho_district": round(rho, 3), "p_district": float(f"{pv:.2g}"), "rho_year": round(yr_rho, 3),
           "p_year": float(f"{yr_p:.2g}"), "error_by_score_third": by_group.round(2).to_dict(),
           "error_by_flag": by_flag.error.round(2).to_dict(), "n_by_flag": by_flag.n.to_dict(),
           "red_drivers": drivers.to_dict()}
    (OUT10 / "summary.json").write_text(json.dumps(res, indent=2))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 6), gridspec_kw={"width_ratios": [1.4, 1]})
    for f, g in t.groupby("flag"):
        a1.scatter(g.score, g.rel * 100, s=22, alpha=0.7, color=FLAG_COLOR[f], edgecolor="black",
                   linewidth=0.3, label=f"{f.capitalize()} (n = {len(g)})")
    style(a1, title="(a) Unusual-Season Score against Error", xlabel="Unusual-season score",
          ylabel="Absolute error (%)")
    a1.legend(fontsize=LEGEND, loc="upper left")
    order = [f for f in ("green", "amber", "red") if f in by_flag.index]
    bars = a2.bar(order, by_flag.loc[order, "error"], color=[FLAG_COLOR[f] for f in order],
                  edgecolor="black", width=0.6)
    for b, v in zip(bars, by_flag.loc[order, "error"]):
        a2.text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.1f}", ha="center", fontsize=12)
    style(a2, title="(b) Mean Error by Flag", xlabel="Flag", ylabel="Mean absolute error (%)")
    a2.set_xticks(range(len(order)), [o.capitalize() for o in order], fontsize=13, fontweight="bold")
    fig.text(0.5, -0.02, f"XGBoost, each season 2015-2025 forecast from earlier seasons only. "
             f"Spearman rho (district level) = {rho:.2f}.", ha="center", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT10 / "score_vs_error.png")
    plt.close(fig)
    return res


# ---------------------------------------------------------------- phase 11
def adaptive(cal: pd.DataFrame, test: pd.DataFrame, use: str = "score") -> pd.DataFrame:
    """Normalized conformal range for `test` from calibration rows `cal` (columns rel, score)."""
    x = cal[use].to_numpy()
    A = np.column_stack([np.ones_like(x), x])
    c0, c1 = np.linalg.lstsq(A, cal.rel.to_numpy(), rcond=None)[0]
    if c1 < 0:
        c0, c1 = cal.rel.mean(), 0.0
    floor = 0.25 * cal.rel.mean()
    sig_cal = np.maximum(c0 + c1 * x, floor)
    q = T.quantile_q(cal.rel.to_numpy() / sig_cal)
    sig = np.maximum(c0 + c1 * test[use].to_numpy(), floor)
    return test.assign(half=q * sig, c1=c1)


def ranges(p: pd.DataFrame, sc: pd.DataFrame, new26: pd.DataFrame | None = None, flood: bool = False) -> pd.DataFrame:
    """Three range methods for each test season, all calibrated on earlier seasons only:
    const  one 80% quantile for all (= 02_past_only)
    adapt  method A, normalized conformal (range grows linearly with the score)
    group  method B, separate 80% quantiles for green and for flagged (amber/red; with
           flood=True also districts with a major flood the monsoon before)."""
    d = p.merge(sc, on=["district", "year"])
    out = []
    years = list(range(FIRST_TEST, d.year.max() + 1)) + ([2026] if new26 is not None else [])
    for y in years:
        cal = d[(d.year >= FIRST_CAL) & (d.year < y)]
        test = (d[d.year == y] if y != 2026 else new26).copy()
        for t in (cal, test):
            t["flagged"] = (t.flag != "green") | ((t.flood_major == 1) if flood else False)
        q_all = T.quantile_q(cal.rel.to_numpy())
        q = {}
        for f in (False, True):
            c = cal[cal.flagged == f].rel.to_numpy()
            q[f] = T.quantile_q(c) if len(c) >= MIN_GROUP else q_all
        a = adaptive(cal, test, "score")
        out.append(a.assign(half_const=q_all, half_group=np.where(test.flagged, q[True], q[False])))
    r = pd.concat(out, ignore_index=True)
    for k, h in (("const", r.half_const), ("adapt", r.half), ("group", r.half_group)):
        r[f"lo_{k}"], r[f"hi_{k}"] = r.pred * (1 - h), r.pred * (1 + h)
        r[f"in_{k}"] = (r.yield_t_ha >= r[f"lo_{k}"]) & (r.yield_t_ha <= r[f"hi_{k}"])
        r[f"width_{k}"] = 2 * h * 100
    return r


def summarize(r: pd.DataFrame) -> pd.DataFrame:
    r = r[r.yield_t_ha.notna()]
    parts = {"all 2015-2025": r, "2015-2020": r[r.year.isin(DEV)], "2021-2025": r[r.year.isin(CHECK)]}
    for f in ("green", "amber", "red"):
        parts[f"flag {f}"] = r[r.flag == f]
    parts["major flood last monsoon"] = r[r.flood_major == 1]
    rows = []
    for name, g in parts.items():
        rows.append({"group": name, "n": len(g),
                     "coverage_const": g.in_const.mean() * 100, "width_const": g.width_const.mean(),
                     "coverage_adapt": g.in_adapt.mean() * 100, "width_adapt": g.width_adapt.mean(),
                     "coverage_group": g.in_group.mean() * 100, "width_group": g.width_group.mean()})
    return pd.DataFrame(rows)


def phase11(p: pd.DataFrame, sc: pd.DataFrame, new26: pd.DataFrame) -> pd.DataFrame:
    OUT11.mkdir(parents=True, exist_ok=True)
    r = ranges(p, sc, new26)
    s = summarize(r)
    s.to_csv(OUT11 / "coverage_width.csv", index=False, float_format="%.2f")
    cols = ["district", "year", "yield_t_ha", "pred", "score", "flag", "top_input", "top_z",
            "lo_const", "hi_const", "lo_adapt", "hi_adapt", "lo_group", "hi_group",
            "in_const", "in_adapt", "in_group"]
    r[r.year < 2026][cols].to_csv(OUT11 / "predictions.csv", index=False, float_format="%.4f")
    f26 = r[r.year == 2026][["district", "pred", "score", "flag", "top_input", "top_z",
                              "lo_const", "hi_const", "lo_group", "hi_group"]].sort_values("score", ascending=False)
    f26.to_csv(OUT11 / "forecast_2026_flags.csv", index=False, float_format="%.4f")

    groups = ["all 2015-2025", "flag green", "flag amber", "flag red"]
    g = s.set_index("group").loc[[x for x in groups if x in set(s.group)]]
    labels = [x.replace("flag ", "").replace("all 2015-2025", "All").capitalize() + f"\n(n = {n})"
              for x, n in zip(g.index, g.n)]
    xx = np.arange(len(g))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(18, 6.5))
    for ax, key, title, ylab in ((a1, "coverage", "(a) Coverage of True Yield", "Coverage (%)"),
                                 (a2, "width", "(b) Mean Range Width", "Range width (% of forecast)")):
        for k, (m, lab, colr) in enumerate((("const", "Same range for all (run 02)", COLORS["reference"]),
                                            ("adapt", "A: widens with score", COLORS["rf"]),
                                            ("group", "B: separate for green / flagged", COLORS["xgboost"]))):
            v = g[f"{key}_{m}"].to_numpy()
            b = ax.bar(xx + (k - 1) * 0.27, v, 0.27, color=colr, edgecolor="black", label=lab)
            for bb, vv in zip(b, v):
                ax.text(bb.get_x() + bb.get_width() / 2, vv + 0.8, f"{vv:.0f}", ha="center", fontsize=12)
        style(ax, title=title, xlabel="Seasons 2015-2025, by flag", ylabel=ylab)
        ax.set_xticks(xx, labels, fontsize=13, fontweight="bold")
    a1.axhline(COVERAGE * 100, color="black", linestyle="--", linewidth=1.2)
    a1.set_ylim(0, 110)
    h, l = a1.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, fontsize=LEGEND + 1, frameon=False, bbox_to_anchor=(0.5, 1.07))
    fig.text(0.5, -0.03, "XGBoost, past-only. Dashed line: nominal 80%.", ha="center", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT11 / "coverage_width_by_flag.png")
    plt.close(fig)
    return s


# ---------------------------------------------------------------- phase 12
def flood_test(p: pd.DataFrame, allx: pd.DataFrame, new26: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """Within each flood season: flooded districts against the rest."""
    # trend gap also for 2011 (before FIRST_CAL): trend from earlier seasons
    rows = []
    for y in (2011, 2012):
        tr, te = allx[allx.year < y], allx[allx.year == y]
        tg = (te.yield_t_ha - T.fit_predict("reference", tr, te, feats)) / T.fit_predict("reference", tr, te, feats)
        rows.append(te[["district", "year", "flood_major", "flood_any"]].assign(trend_gap=tg.to_numpy()))
    tg = pd.concat(rows + [p[["district", "year", "flood_major", "flood_any", "trend_gap", "err"]]], ignore_index=True)
    rng = np.random.default_rng(0)
    out = []
    for season in (2011, 2015, 2023, 2024):
        g = tg[tg.year == season]
        for lev in ("flood_major", "flood_any"):
            for col in ("trend_gap", "err"):
                if col not in g or g[col].isna().all():
                    continue
                a, b = g[g[lev] == 1][col] * 100, g[g[lev] == 0][col] * 100
                diff = a.mean() - b.mean()
                v, k = g[col].to_numpy() * 100, len(a)
                perm = np.array([v[idx[:k]].mean() - v[idx[k:]].mean()
                                 for idx in (rng.permutation(len(v)) for _ in range(5000))])
                out.append({"season": season, "flooded": lev.replace("flood_", ""), "measure": col,
                            "n_flooded": k, "flooded_mean": a.mean(), "others_mean": b.mean(),
                            "difference": diff, "p_perm": (np.abs(perm) >= abs(diff)).mean()})
    ft = pd.DataFrame(out)
    # 2026: forecast change against trend, flooded against others (no actual yet)
    tr = allx
    n26 = new26.copy()
    n26["trend"] = T.fit_predict("reference", tr, n26, feats)
    n26["model_vs_trend"] = (n26.pred - n26.trend) / n26.trend * 100
    for lev in ("flood_major", "flood_any"):
        a, b = n26[n26[lev] == 1].model_vs_trend, n26[n26[lev] == 0].model_vs_trend
        ft = pd.concat([ft, pd.DataFrame([{"season": 2026, "flooded": lev.replace("flood_", ""),
                                           "measure": "forecast_vs_trend (no actual yet)",
                                           "n_flooded": len(a), "flooded_mean": a.mean(),
                                           "others_mean": b.mean(), "difference": a.mean() - b.mean(),
                                           "p_perm": np.nan}])], ignore_index=True)
    return ft


def try_inputs(df: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """Phase 13 rule: extra inputs, choose on 2015-2020, check on 2021-2025."""
    rows = []
    for name, extra in (("v0 baseline", []), ("v8 + green-up gap", ["greenup_gap"]),
                        ("v9 + flood last monsoon", ["flood_major"]),
                        ("v10 + both", ["greenup_gap", "flood_major"])):
        f = feats + extra
        preds = []
        for y in range(FIRST_TEST, df.year.max() + 1):
            tr, te = df[df.year < y], df[df.year == y]
            preds.append(te.assign(pred=T.fit_predict("xgboost", tr, te, f)))
        pr = pd.concat(preds)
        ape = (pr.pred - pr.yield_t_ha).abs() / pr.yield_t_ha * 100
        r = {"variant": name}
        for tag, yrs in (("2015-2020", DEV), ("2021-2025", CHECK), ("2015-2025", range(2015, 2026))):
            r[f"error_{tag}"] = ape[pr.year.isin(yrs)].mean()
        fl = pr.flood_major == 1
        r["error_flooded_major"] = ape[fl].mean()
        rows.append(r)
    t = pd.DataFrame(rows)
    t["chosen"] = t.variant == t.loc[t["error_2015-2020"].idxmin(), "variant"]
    return t


def greenup_correction(p: pd.DataFrame) -> pd.DataFrame:
    """v11: XGBoost forecast times (1 + b * green-up gap), b = slope of signed error on the
    gap over the calibration seasons (2013 to y-1). Missing gap = no correction."""
    out = []
    for y in range(FIRST_TEST, p.year.max() + 1):
        cal = p[(p.year < y)].dropna(subset=["greenup_gap"])
        b = np.polyfit(cal.greenup_gap, cal.err, 1)[0]
        t = p[p.year == y]
        out.append(t.assign(pred2=t.pred * (1 + b * t.greenup_gap.fillna(0)), b=b))
    t = pd.concat(out)
    ape = (t.pred2 - t.yield_t_ha).abs() / t.yield_t_ha * 100
    r = {"variant": "v11 linear green-up correction"}
    for tag, yrs in (("2015-2020", DEV), ("2021-2025", CHECK), ("2015-2025", range(2015, 2026))):
        r[f"error_{tag}"] = ape[t.year.isin(yrs)].mean()
    r["error_flooded_major"] = ape[t.flood_major == 1].mean()
    r["slope_range"] = f"{t.b.min():.4f} to {t.b.max():.4f} per day"
    return pd.DataFrame([r])


def phase12(p: pd.DataFrame, sc: pd.DataFrame, allx: pd.DataFrame, new26: pd.DataFrame, feats: list[str]) -> dict:
    OUT12.mkdir(parents=True, exist_ok=True)
    ft = flood_test(p, allx, new26, feats)
    ft.to_csv(OUT12 / "flood_effect.csv", index=False, float_format="%.3f")
    t = p[p.year >= FIRST_TEST].dropna(subset=["greenup_gap"])
    rho_e, p_e = spearmanr(t.greenup_gap, t.err)
    rho_a, p_a = spearmanr(t.greenup_gap.abs(), t.rel)
    gg = allx[allx.year >= 2011].dropna(subset=["greenup_gap"])
    late = gg.groupby("flood_major").greenup_gap.mean().round(2).to_dict()
    var = try_inputs(allx, feats)
    var = pd.concat([var, greenup_correction(p)], ignore_index=True)
    var["chosen"] = var.variant == var.loc[var["error_2015-2020"].idxmin(), "variant"]
    var.to_csv(OUT12 / "variants.csv", index=False, float_format="%.2f")
    # flood as a reason to widen: major flood the monsoon before counts as flagged (method B)
    r = ranges(p, sc, new26, flood=True)
    fl = r[(r.flood_major == 1) & r.yield_t_ha.notna()]
    res = {"greenup_gap_vs_signed_error_rho": round(rho_e, 3), "p": float(f"{p_e:.2g}"),
           "abs_greenup_gap_vs_abs_error_rho": round(rho_a, 3), "p_abs": float(f"{p_a:.2g}"),
           "greenup_gap_mean_by_major_flood_days": late,
           "flooded_major_seasons_coverage_const": round(fl.in_const.mean() * 100, 1),
           "flooded_major_seasons_coverage_with_flood_widening": round(fl.in_group.mean() * 100, 1),
           "flooded_major_seasons_width_const": round(fl.width_const.mean(), 1),
           "flooded_major_seasons_width_with_flood_widening": round(fl.width_group.mean(), 1),
           "n_flooded_major_test_rows": int(len(fl))}
    (OUT12 / "summary.json").write_text(json.dumps(res, indent=2))
    summarize(r).to_csv(OUT12 / "coverage_width_score_plus_flood.csv", index=False, float_format="%.2f")

    m = ft[(ft.flooded == "major") & (ft.measure == "trend_gap")]
    fig, ax = plt.subplots(figsize=(11, 6))
    xx = np.arange(len(m))
    ax.bar(xx - 0.19, m.flooded_mean, 0.38, color=COLORS["xgboost"], edgecolor="black", label="Flooded districts (major)")
    ax.bar(xx + 0.19, m.others_mean, 0.38, color=COLORS["reference"], edgecolor="black", label="Other districts")
    for i, row in enumerate(m.itertuples()):
        top = max(row.flooded_mean, row.others_mean, 0)
        ax.text(i, top + 0.6, f"p = {row.p_perm:.2f}", ha="center", fontsize=12)
    ax.axhline(0, color="black", linewidth=1)
    style(ax, title="Wheat Yield against Trend in the Season after a Flood",
          xlabel="Wheat season (flood in the monsoon before)", ylabel="Yield against trend (%)")
    ax.set_xticks(xx, [f"{s}\n(n = {n})" for s, n in zip(m.season, m.n_flooded)], fontsize=13, fontweight="bold")
    ax.legend(fontsize=LEGEND, loc="lower left")
    fig.text(0.5, -0.03, "Trend fitted on earlier seasons only. p: permutation test within the season.",
             ha="center", fontsize=12)
    fig.tight_layout()
    fig.savefig(OUT12 / "flood_effect.png")
    plt.close(fig)
    return res | {"variants": var.round(2).to_dict("records")}


def main() -> None:
    df, n26 = load()
    feats = [c for c in T.CANDIDATES if c in df.columns]
    sc = scores(pd.concat([df, n26]))
    p = one_ahead(df, feats)
    f26 = pd.read_csv(RES / "01_baseline_loyo" / "forecast_2026.csv")[["district", "pred"]]
    new26 = n26.merge(f26, on="district").merge(sc[sc.year == 2026], on=["district", "year"])
    print("phase 10", json.dumps(phase10(p, sc), indent=1))
    print("phase 11\n", phase11(p, sc, new26).round(1).to_string(index=False))
    print("phase 12", json.dumps(phase12(p, sc, df, new26, feats), indent=1))


if __name__ == "__main__":
    main()
