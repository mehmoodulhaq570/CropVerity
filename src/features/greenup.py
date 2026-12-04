"""Phase 12: wheat green-up day per district and season, from the 16-day NDVI composites.

Season = harvest year y. Composites from 16 Oct (y-1) up to the one starting 6 Mar y
(ends 21 Mar, inside the 31 March cutoff).
    low   lowest NDVI among composites starting 16 Oct - 3 Dec (fields bare after
          rice/cotton, before wheat)
    peak  highest NDVI after the low
    green-up day = first day after the low when NDVI reaches low + half of (peak - low),
          linear between composite start dates, counted in days from 1 Oct (y-1).
A late green-up points to late sowing (after floods, late rice harvest).

Inputs:  PROCESSED/ndvi_district_composite.csv (2008-2025)
         PROCESSED/forecast_2026/ndvi_district_composite.csv (2026, if present)
Output:  PROCESSED/greenup_district_season.csv  (district, year, greenup_day, ndvi_low, ndvi_amp)
Run from the repo root:
    python -m src.features.greenup
"""

import numpy as np
import pandas as pd

from src.config import PROCESSED

LOW_END = (12, 3)     # last composite start (month, day) that can be the pre-sowing low
LAST_START = (3, 6)   # last composite start inside the cutoff


def season_greenup(g: pd.DataFrame, year: int) -> dict | None:
    s = g[(g.start >= pd.Timestamp(year - 1, 10, 16)) & (g.start <= pd.Timestamp(year, *LAST_START))]
    s = s.dropna(subset=["ndvi"]).sort_values("start")
    early = s[s.start <= pd.Timestamp(year - 1, *LOW_END)]
    if len(early) < 2 or len(s) < 6:
        return None
    i_low = early.ndvi.idxmin()
    after = s[s.start >= s.start[i_low]]
    low, peak = after.ndvi.iloc[0], after.ndvi.max()
    if peak - low < 0.05:
        return None
    half = low + 0.5 * (peak - low)
    days = (after.start - pd.Timestamp(year - 1, 10, 1)).dt.days.to_numpy()
    v = after.ndvi.to_numpy()
    k = int(np.argmax(v >= half))
    day = days[k] if k == 0 else days[k - 1] + (half - v[k - 1]) / (v[k] - v[k - 1]) * (days[k] - days[k - 1])
    return {"year": year, "greenup_day": round(float(day), 1), "ndvi_low": low, "ndvi_amp": peak - low}


def main() -> None:
    parts = [pd.read_csv(PROCESSED / "ndvi_district_composite.csv", parse_dates=["start"])]
    f26 = PROCESSED / "forecast_2026" / "ndvi_district_composite.csv"
    if f26.exists():
        parts.append(pd.read_csv(f26, parse_dates=["start"]))
    c = pd.concat(parts).drop_duplicates(["district", "start"])
    rows = []
    for d, g in c.groupby("district"):
        for y in range(2008, c.start.max().year + 1):
            r = season_greenup(g, y)
            if r:
                rows.append({"district": d} | r)
    out = pd.DataFrame(rows)
    out.to_csv(PROCESSED / "greenup_district_season.csv", index=False, float_format="%.4f")
    print(f"{len(out)} district-seasons, years {out.year.min()}-{out.year.max()}")
    print(out.groupby("year").greenup_day.agg(["mean", "std", "count"]).round(1).to_string())


if __name__ == "__main__":
    main()
