"""Step C: wheat green-up day per district and season from Sentinel-2 (HLS S30, 30 m) at
sample cropland points (src.download.hls_appeears, 25 points per district).

Per point and season (harvest year y, dates 15 Oct y-1 to 31 Mar y, the forecast cut-off):
    clear   Fmask bits 1-5 all 0 (no cloud, cloud nearby, shadow, snow, water); NDVI valid
    smooth  running median over 3 clear dates (removes single haze or cloud-edge dips)
    low     lowest smoothed NDVI up to 3 Dec (bare field before wheat)
    peak    highest smoothed NDVI after the low; points with peak - low < MIN_AMP are
            skipped (not a winter crop, or too few clear dates)
    green-up day = first date after the low when NDVI reaches low + half of (peak - low),
            linear between dates, in days from 1 Oct (y-1). Same rule as the MODIS
            version in src.features.greenup.
Per district: median green-up day over its points (`greenup_day_s2`), number of points used
(`n_points`), and spread between points (`iqr_days`).

Output: PROCESSED/greenup_s2_district_season.csv
Run from the repo root:
    python -m src.features.greenup_s2
"""

import numpy as np
import pandas as pd

from src.config import PROCESSED, RAW

SRC = RAW / "hls_points"
NAME = "punjab-wheat-hls-points-2017-2026"
MIN_AMP = 0.15
MIN_CLEAR = 8


def load() -> pd.DataFrame:
    v = pd.read_csv(SRC / f"{NAME}-HLSS30-VI-020-results.csv", usecols=["Category", "ID", "Date", "HLSS30_VI_020_NDVI"])
    q = pd.read_csv(SRC / f"{NAME}-HLSS30-020-results.csv", usecols=["ID", "Date", "HLSS30_020_Fmask"])
    d = v.merge(q, on=["ID", "Date"], how="inner")
    d = d.rename(columns={"Category": "district", "ID": "id", "HLSS30_VI_020_NDVI": "ndvi", "HLSS30_020_Fmask": "fmask"})
    d["date"] = pd.to_datetime(d.Date)
    ok = d.fmask.notna() & ((d.fmask.fillna(255).astype(int) & 0b111110) == 0) & d.ndvi.between(-1, 1)
    d = d[ok].drop(columns="Date")
    d["year"] = d.date.dt.year + (d.date.dt.month >= 10)
    d = d[(d.date.dt.month >= 10) | (d.date.dt.month <= 3)]           # cut-off 31 March
    return d.drop_duplicates(["id", "date"])


def point_greenup(s: pd.DataFrame, year: int) -> float | None:
    s = s.sort_values("date")
    if len(s) < MIN_CLEAR:
        return None
    v = s.ndvi.rolling(3, center=True, min_periods=1).median().to_numpy()
    days = (s.date - pd.Timestamp(year - 1, 10, 1)).dt.days.to_numpy()
    early = s.date.to_numpy() <= np.datetime64(f"{year - 1}-12-03")
    if early.sum() < 2:
        return None
    i_low = int(np.argmin(np.where(early, v, np.inf)))
    v, days = v[i_low:], days[i_low:]
    low, peak = v[0], v.max()
    if peak - low < MIN_AMP:
        return None
    half = low + 0.5 * (peak - low)
    k = int(np.argmax(v >= half))
    if k == 0:
        return float(days[0])
    return float(days[k - 1] + (half - v[k - 1]) / (v[k] - v[k - 1]) * (days[k] - days[k - 1]))


def main() -> None:
    d = load()
    rows = []
    for (pid, year), s in d.groupby(["id", "year"]):
        day = point_greenup(s, year)
        rows.append({"id": pid, "district": s.district.iloc[0], "year": year, "greenup_day": day,
                     "n_clear": len(s)})
    pts = pd.DataFrame(rows)
    pts.to_csv(PROCESSED / "greenup_s2_points.csv", index=False, float_format="%.1f")
    ok = pts.dropna(subset=["greenup_day"])
    out = ok.groupby(["district", "year"]).greenup_day.agg(
        greenup_day_s2="median", n_points="size",
        iqr_days=lambda x: x.quantile(0.75) - x.quantile(0.25)).reset_index()
    out = out[out.n_points >= 5]
    out.to_csv(PROCESSED / "greenup_s2_district_season.csv", index=False, float_format="%.1f")
    print(f"points used {len(ok)} of {len(pts)} point-seasons; median clear dates {pts.n_clear.median():.0f}")
    print(out.groupby("year").agg(mean_day=("greenup_day_s2", "mean"), sd=("greenup_day_s2", "std"),
                                  districts=("district", "size"), points=("n_points", "mean")).round(1).to_string())


if __name__ == "__main__":
    main()
