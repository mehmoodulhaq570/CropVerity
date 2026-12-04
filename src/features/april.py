"""Step A (April update): district features for 1-15 April, harvest years 2008-2026.

For the mid-April forecast only; the main (31 March) forecast does not use them.
    rain_apr_mm           CHIRPS rain 1-15 April, cropland-weighted district mean
    heavy_rain_days_apr   days with at least 10 mm (district mean): storm and hail proxy
    tmax_apr_c            mean daily max temperature 1-15 April (ERA5-Land via Open-Meteo)
    heat_days_apr_35      days with daily max at least 35 C
    ndvi_late_mar         NDVI of the composite starting 22 March (ends 6 April)
    ndvi_drop             ndvi_late_mar minus the season NDVI peak (early drying)

Inputs: RAW/chirps_april/, RAW/era5_april/ (src.download.april),
        PROCESSED/ndvi_district_composite.csv and forecast_2026/ndvi_district_composite.csv,
        PROCESSED/model_table.csv and results/01_baseline_loyo/forecast_2026.csv (NDVI peak).
Output: PROCESSED/april_district_season.csv
Run from the repo root:
    python -m src.features.april
"""

import numpy as np
import pandas as pd
import xarray as xr

from src.config import PROCESSED, RAW, REPO
from src.features.grid import district_mean, district_weights

YEARS = range(2008, 2027)


def weather() -> pd.DataFrame:
    rows, Wr, Wt = [], None, None
    for y in YEARS:
        fr, ft = RAW / "chirps_april" / f"chirps_apr_{y}.nc", RAW / "era5_april" / f"t2m_apr_{y}.nc"
        if not (fr.exists() and ft.exists()):
            print(f"missing {y}")
            continue
        with xr.open_dataset(fr) as d:
            if Wr is None:
                names, Wr = district_weights(d.lon.values, d.lat.values)
            rain, _ = district_mean(Wr, d.prcp.values.astype("float64"))
        with xr.open_dataset(ft) as d:
            if Wt is None:
                _, Wt = district_weights(d.lon.values, d.lat.values)
            tmax, _ = district_mean(Wt, d.tmax.values)
        for i, n in enumerate(names):
            rows.append({"district": n, "year": y, "rain_apr_mm": rain[:, i].sum(),
                         "heavy_rain_days_apr": int((rain[:, i] >= 10).sum()),
                         "tmax_apr_c": np.nanmean(tmax[:, i]),
                         "heat_days_apr_35": int((tmax[:, i] >= 35).sum())})
    return pd.DataFrame(rows)


def ndvi() -> pd.DataFrame:
    c = pd.concat([pd.read_csv(PROCESSED / "ndvi_district_composite.csv", parse_dates=["start"]),
                   pd.read_csv(PROCESSED / "forecast_2026" / "ndvi_district_composite.csv", parse_dates=["start"])])
    late = c[(c.start.dt.month == 3) & (c.start.dt.day >= 20)].assign(year=lambda d: d.start.dt.year)
    late = late.groupby(["district", "year"]).ndvi.mean().rename("ndvi_late_mar").reset_index()
    peak = pd.concat([pd.read_csv(PROCESSED / "model_table.csv")[["district", "year", "ndvi_peak"]],
                      pd.read_csv(REPO / "results" / "01_baseline_loyo" / "forecast_2026.csv")[["district", "year", "ndvi_peak"]]])
    out = late.merge(peak, on=["district", "year"], how="left")
    out["ndvi_drop"] = out.ndvi_late_mar - out.ndvi_peak
    return out.drop(columns="ndvi_peak")


def main() -> None:
    out = weather().merge(ndvi(), on=["district", "year"], how="left")
    out.to_csv(PROCESSED / "april_district_season.csv", index=False, float_format="%.4f")
    print(f"{len(out)} rows, years {out.year.min()}-{out.year.max()}")
    print(out.groupby("year")[["rain_apr_mm", "heavy_rain_days_apr", "tmax_apr_c", "heat_days_apr_35",
                               "ndvi_late_mar", "ndvi_drop"]].mean().round(2).to_string())


if __name__ == "__main__":
    main()
