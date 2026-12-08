"""Step C (Sentinel-2 green-up): is the 30 m Sentinel-2 green-up date a sharper signal than
the 250 m MODIS one (run 06)?

Green-up gap = this season's green-up day minus the district's mean over earlier seasons
(past-only). Sentinel-2 starts in 2017, so its gap needs at least 2 earlier seasons and
exists from 2019; MODIS gap as in run 06 (at least 3 earlier seasons, from 2008).
1. Agreement: Sentinel-2 against MODIS green-up day, same district-seasons.
2. Signal: gap against the run 02 signed error (yield against the 31 March forecast),
   2019-2025, both sources on the same rows. Also within season (season means removed),
   which tests the district-level information only.
3. Correction (as v11 in run 06): forecast times (1 + b * gap), b fitted on earlier seasons
   from 2019. Test years 2021-2025 (only 2 calibration seasons for 2021, so read with care).
4. 2026: Sentinel-2 gap per district.
A full model input is not tried: before 2019 the gap is missing, so a past-only model would
train mostly on empty rows.

Outputs in results/09_sentinel2/.
Run from the repo root (a few seconds):
    python -m src.models.sentinel2
"""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.config import PROCESSED, REPO
from src.models.train import COLORS, LEGEND, style

OUT = REPO / "results" / "09_sentinel2"
LATE = 10   # days later than the district's normal


def gap(df: pd.DataFrame, col: str, min_prev: int) -> pd.Series:
    df = df.sort_values(["district", "year"])
    prev = df.groupby("district")[col].transform(lambda s: s.shift(1).expanding(min_periods=min_prev).mean())
    return (df[col] - prev).reindex(df.index)


def load() -> pd.DataFrame:
    s2 = pd.read_csv(PROCESSED / "greenup_s2_district_season.csv")
    mo = pd.read_csv(PROCESSED / "greenup_district_season.csv")[["district", "year", "greenup_day"]]
    mo["gap_modis"] = gap(mo, "greenup_day", 3)
    s2["gap_s2"] = gap(s2, "greenup_day_s2", 2)
    p = pd.read_csv(REPO / "results" / "02_past_only" / "past_predictions.csv")
    p = p[p.model == "xgboost"][["district", "year", "yield_t_ha", "pred", "lo", "hi"]]
    p["err"] = (p.yield_t_ha - p.pred) / p.pred
    d = s2.merge(mo, on=["district", "year"], how="left").merge(p, on=["district", "year"], how="left")
    return d


def rho(a: pd.Series, b: pd.Series) -> dict:
    r, pv = spearmanr(a, b)
    return {"rho": round(float(r), 3), "p": float(f"{pv:.2g}"), "n": int(len(a))}


def correction(t: pd.DataFrame, col: str) -> dict:
    out = []
    for y in range(2021, 2026):
        cal = t[(t.year < y)].dropna(subset=[col])
        b = np.polyfit(cal[col], cal.err, 1)[0]
        x = t[t.year == y]
        out.append(x.assign(pred2=x.pred * (1 + b * x[col].fillna(0)), b=b))
    x = pd.concat(out)
    ape0 = ((x.pred - x.yield_t_ha).abs() / x.yield_t_ha * 100).mean()
    ape1 = ((x.pred2 - x.yield_t_ha).abs() / x.yield_t_ha * 100).mean()
    return {"error_02_2021_2025": round(ape0, 2), "error_corrected_2021_2025": round(ape1, 2),
            "slope_per_day": [round(v, 4) for v in x.groupby("year").b.first()]}


def plot(d: pd.DataFrame, t: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    ax = axes[0]
    a = d.dropna(subset=["greenup_day"])
    ax.scatter(a.greenup_day, a.greenup_day_s2, s=16, color=COLORS["xgboost"], alpha=0.6)
    lim = [min(a.greenup_day.min(), a.greenup_day_s2.min()) - 5, max(a.greenup_day.max(), a.greenup_day_s2.max()) + 5]
    ax.plot(lim, lim, color="black", linestyle="--", linewidth=1)
    ax.set_xlim(lim); ax.set_ylim(lim)
    style(ax, "(a) Green-Up Day: Sentinel-2 vs MODIS", "MODIS green-up (days from 1 Oct)",
          "Sentinel-2 green-up (days from 1 Oct)")
    ax = axes[1]
    for col, c, lab in (("gap_modis", COLORS["reference"], "MODIS (250 m)"), ("gap_s2", COLORS["xgboost"], "Sentinel-2 (30 m)")):
        ax.scatter(t[col], t.err * 100, s=16, color=c, alpha=0.6, label=lab)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.axvline(0, color="black", linestyle="--", linewidth=1)
    style(ax, "(b) Green-Up Gap vs Forecast Error", "Green-up gap (days later than normal)",
          "Yield vs 31 March forecast (%)")
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, frameon=False, fontsize=LEGEND, bbox_to_anchor=(0.5, 1.04))
    fig.text(0.5, -0.03, "Panel (a): seasons 2017-2025. Panel (b): 2019-2025, run 02 past-only XGBoost forecasts; "
             "the same district-seasons for both sources.", ha="center", fontsize=12)
    fig.savefig(OUT / "sentinel2_greenup.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    d.to_csv(OUT / "greenup_s2_vs_modis.csv", index=False, float_format="%.4f")
    res = {}
    a = d.dropna(subset=["greenup_day", "greenup_day_s2"])
    an = a.assign(s2=a.greenup_day_s2 - a.groupby("year").greenup_day_s2.transform("mean"),
                  mo=a.greenup_day - a.groupby("year").greenup_day.transform("mean"))
    res["agreement_day"] = rho(a.greenup_day, a.greenup_day_s2)
    res["agreement_within_season"] = rho(an.mo, an.s2)
    res["mean_day_s2_minus_modis"] = round(float((a.greenup_day_s2 - a.greenup_day).mean()), 1)

    t = d.dropna(subset=["gap_s2", "gap_modis", "err"]).copy()
    w = t.assign(**{c: t[c] - t.groupby("year")[c].transform("mean") for c in ("gap_s2", "gap_modis", "err")})
    res["signal_2019_2025"] = {"s2_gap_vs_error": rho(t.gap_s2, t.err), "modis_gap_vs_error": rho(t.gap_modis, t.err),
                               "s2_within_season": rho(w.gap_s2, w.err), "modis_within_season": rho(w.gap_modis, w.err)}
    late = {}
    for col in ("gap_s2", "gap_modis"):
        m = t[col] > LATE
        x = t[m]
        late[col] = {"n_late": int(m.sum()), "yield_vs_forecast_late": round(x.err.mean() * 100, 2),
                     "yield_vs_forecast_others": round(t[~m].err.mean() * 100, 2),
                     "coverage_late": round(((x.yield_t_ha >= x.lo) & (x.yield_t_ha <= x.hi)).mean() * 100, 1)}
    res[f"late_over_{LATE}_days"] = late
    res["correction_s2"] = correction(t.assign(err=t.err), "gap_s2")
    res["correction_modis_same_rows"] = correction(t, "gap_modis")
    by_year = t.groupby("year").apply(lambda g: pd.Series({
        "n": len(g), "rho_s2": spearmanr(g.gap_s2, g.err)[0], "rho_modis": spearmanr(g.gap_modis, g.err)[0]}),
        include_groups=False).round(3)
    by_year.to_csv(OUT / "signal_by_year.csv")
    res["rho_by_year"] = by_year.reset_index().to_dict("records")

    n26 = d[d.year == 2026][["district", "greenup_day_s2", "gap_s2", "n_points"]].sort_values("gap_s2", ascending=False)
    n26.to_csv(OUT / "greenup_2026.csv", index=False, float_format="%.1f")
    res["2026"] = {"mean_gap_days": round(float(n26.gap_s2.mean()), 1),
                   "late_districts": n26[n26.gap_s2 > LATE].district.tolist()}
    plot(d, t)
    (OUT / "summary.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
