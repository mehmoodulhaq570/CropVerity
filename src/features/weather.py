"""Weather features per district and season, over cropland only.

Season = harvest year y: Nov (y-1) to Mar (y). Only data up to 31 March is used.
Rain (CHIRPS daily, mm):
    rain_novmar_mm       total Nov-Mar rainfall
    dry_spell_days       longest run of days with < 1 mm, Nov-Mar
Temperature (ERA5-Land hourly 2 m, days in Pakistan time UTC+5, deg C):
    tmax_mar_c           mean daily maximum in March
    heat_days_mar_35     March days with daily maximum > 35 C
    tmean_febmar_c       mean daily temperature Feb-Mar
District daily values are cropland-weighted means of grid values.

Output: PROCESSED/weather_district_season.csv
Run from the repo root:
    python -m src.features.weather            # uses whatever files exist
    python -m src.features.weather --strict   # fail if any year is missing
    python -m src.features.weather --year 2026   # one forecast season -> PROCESSED/forecast_2026/
"""

import sys

import numpy as np
import pandas as pd
import xarray as xr

from src.config import PROCESSED, RAW
from src.features.grid import district_mean, district_weights

YEARS = range(2008, 2026)
OUT = PROCESSED / "weather_district_season.csv"
LOCAL = pd.Timedelta(hours=5)  # Pakistan Standard Time


def longest_run(dry: np.ndarray) -> int:
    best = run = 0
    for d in dry:
        run = run + 1 if d else 0
        best = max(best, run)
    return best


def rain_features(strict: bool) -> pd.DataFrame:
    rows, W = [], None
    for y in YEARS:
        f = RAW / "chirps" / f"chirps_{y}.nc"
        if not f.exists():
            if strict:
                raise FileNotFoundError(f)
            continue
        with xr.open_dataset(f) as d:
            d = d.sel(time=slice(f"{y - 1}-11-01", f"{y}-03-31"))
            if W is None:
                names, W = district_weights(d.lon.values, d.lat.values)
            daily, _ = district_mean(W, d.prcp.values.astype("float64"))
        for i, name in enumerate(names):
            rows.append({"district": name, "year": y,
                         "rain_novmar_mm": daily[:, i].sum(),
                         "dry_spell_days": longest_run(daily[:, i] < 1.0)})
    return pd.DataFrame(rows)


def daily_local(files: list) -> xr.Dataset:
    """Daily max/mean 2 m temperature (deg C) per pixel, days in UTC+5."""
    parts = []
    for f in files:
        with xr.open_dataset(f) as d:
            tname = "valid_time" if "valid_time" in d.dims else "time"
            parts.append(d["t2m"].rename({tname: "time"}).load())
    t = xr.concat(parts, dim="time").sortby("time") - 273.15
    t = t.assign_coords(time=t.time + LOCAL)
    g = t.resample(time="1D")
    return xr.Dataset({"tmax": g.max(), "tmean": g.mean()})


def temp_features(strict: bool) -> pd.DataFrame:
    rows, W = [], None
    for y in YEARS:
        # Feb-Mar in UTC+5 lies inside the Jan-Mar part of the harvest-year file.
        files = [RAW / "era5" / f"era5land_t2m_hourly_{y}.nc"]
        if not all(f.exists() for f in files):
            if strict:
                raise FileNotFoundError([str(f) for f in files if not f.exists()])
            continue
        d = daily_local(files)
        if W is None:
            lon = d.longitude.values
            lat = d.latitude.values
            names, W = district_weights(lon, lat)
        mar = d.sel(time=slice(f"{y}-03-01", f"{y}-03-31"))
        febmar = d.sel(time=slice(f"{y}-02-01", f"{y}-03-31"))
        tmax_mar, _ = district_mean(W, mar.tmax.values)
        tmean_fm, _ = district_mean(W, febmar.tmean.values)
        for i, name in enumerate(names):
            rows.append({"district": name, "year": y,
                         "tmax_mar_c": tmax_mar[:, i].mean(),
                         "heat_days_mar_35": int((tmax_mar[:, i] > 35).sum()),
                         "tmean_febmar_c": tmean_fm[:, i].mean()})
    return pd.DataFrame(rows)


def main() -> None:
    global YEARS, OUT
    strict = "--strict" in sys.argv
    if "--year" in sys.argv:
        y = int(sys.argv[sys.argv.index("--year") + 1])
        YEARS, strict = [y], True
        OUT = PROCESSED / f"forecast_{y}" / "weather_district_season.csv"
        OUT.parent.mkdir(exist_ok=True)
    parts = [p for p in (rain_features(strict), temp_features(strict)) if len(p)]
    if not parts:
        sys.exit("no weather data found")
    df = parts[0]
    for p in parts[1:]:
        df = df.merge(p, on=["district", "year"], how="outer")
    df = df.sort_values(["district", "year"])
    df.to_csv(OUT, index=False, float_format="%.3f")
    print(f"{OUT.name}: {len(df)} rows, columns {list(df.columns[2:])}")
    print(df.drop(columns="district").groupby("year").mean().round(1).to_string())


if __name__ == "__main__":
    main()
