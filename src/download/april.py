"""Step A (April update): weather for 1-15 April of each harvest year, 2008-2026.

Rain: CHIRPS v2.0 daily, 0.05 deg, from the IRI Data Library (same source as
src.download.chirps). Saved to RAW/chirps_april/chirps_apr_<year>.nc.

Temperature: ERA5-Land daily max and mean 2 m temperature (local day, UTC+5) from the
Open-Meteo historical archive (https://open-meteo.com, CC BY 4.0), sampled at the
centres of a 0.5 deg grid over Punjab, only cells that hold cropland (101 points).
Copernicus CDS is very slow from here, so this replaces it for April. The March
features still come from CDS ERA5-Land hourly; both are ERA5-Land.
Saved to RAW/era5_april/t2m_apr_<year>.nc with dims (time, lat, lon).

Run from the repo root (about 15 minutes, paced to stay inside the free API limits):
    python -m src.download.april
    python -m src.download.april 2026
"""

import json
import subprocess
import sys
import time
import urllib.request

import numpy as np
import pandas as pd
import xarray as xr

from src.config import RAW, have
from src.download.chirps import BASE, UNIX_JD
from src.features.grid import district_weights

YEARS = range(2008, 2027)
STEP = 0.5
LON = np.arange(69.3 + STEP / 2, 75.4, STEP)
LAT = np.arange(34.1 - STEP / 2, 27.6, -STEP)
API = ("https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}"
       "&start_date={y}-04-01&end_date={y}-04-15&daily=temperature_2m_max,temperature_2m_mean"
       "&timezone=Asia%2FKarachi&models=era5_land")
BATCH = 50


def chirps_april(y: int) -> None:
    out = RAW / "chirps_april" / f"chirps_apr_{y}.nc"
    if have(out):
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".raw.nc")
    url = BASE.format(start=f"1%20Apr%20{y}", end=f"15%20Apr%20{y}")
    subprocess.run(["curl", "-fsS", "--retry", "5", "--retry-all-errors", "-m", "600", "-o", str(tmp), url],
                   check=True)
    with xr.open_dataset(tmp, decode_times=False) as d:
        days = np.floor(d.T.values.astype("float64") - UNIX_JD)
        d = d.assign_coords(T=pd.to_datetime(days, unit="D")).rename(T="time", X="lon", Y="lat").load()
    if d.sizes["time"] != 15:
        raise RuntimeError(f"CHIRPS {y}: {d.sizes['time']} days, expected 15")
    d.to_netcdf(out)
    tmp.unlink()
    print(f"ok     {out.name}", flush=True)


def points() -> list[tuple[int, int]]:
    _, W = district_weights(LON, LAT)
    used = np.flatnonzero(np.asarray(W.sum(axis=0)).ravel() > 0)
    return [(i // len(LON), i % len(LON)) for i in used]


def temp_april(y: int, pts: list[tuple[int, int]]) -> None:
    out = RAW / "era5_april" / f"t2m_apr_{y}.nc"
    if have(out):
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    tmax = np.full((15, len(LAT), len(LON)), np.nan)
    tmean = tmax.copy()
    for k in range(0, len(pts), BATCH):
        b = pts[k:k + BATCH]
        url = API.format(lat=",".join(f"{LAT[r]:.2f}" for r, _ in b),
                         lon=",".join(f"{LON[c]:.2f}" for _, c in b), y=y)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=120) as resp:
                    res = json.load(resp)
                break
            except Exception as e:  # rate limit or network: wait and retry
                print(f"  retry {y} batch {k}: {e}", flush=True)
                time.sleep(60 * (attempt + 1))
        else:
            raise RuntimeError(f"Open-Meteo failed for {y}")
        res = res if isinstance(res, list) else [res]
        for (r, c), item in zip(b, res):
            tmax[:, r, c] = np.array(item["daily"]["temperature_2m_max"], float)
            tmean[:, r, c] = np.array(item["daily"]["temperature_2m_mean"], float)
        time.sleep(8)  # stay well under 600 calls per minute
    t = pd.date_range(f"{y}-04-01", f"{y}-04-15")
    xr.Dataset({"tmax": (("time", "lat", "lon"), tmax), "tmean": (("time", "lat", "lon"), tmean)},
               coords={"time": t, "lat": LAT, "lon": LON},
               attrs={"source": "Open-Meteo historical archive, model era5_land, CC BY 4.0"}).to_netcdf(out)
    print(f"ok     {out.name} ({len(pts)} points)", flush=True)


def main(years=YEARS) -> None:
    pts = points()
    for y in years:
        chirps_april(y)
        temp_april(y, pts)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or YEARS)
