"""Download CHIRPS v2.0 daily rainfall (0.05 deg) over Punjab, one file per season.

Source: IRI/LDEO Climate Data Library, which serves server-side subsets of
UCSB CHIRPS v2.0 daily-improved. UCSB itself now serves v2 daily only as
untiled global files, which would mean ~40 GB of downloads.
Licence: public domain / CC0 (credit: Funk et al. 2015, Climate Hazards Center, UCSB).

Season = 1 Oct (year - 1) to 31 Mar (harvest year), 2008-2025.
Saved to RAW/chirps/chirps_<harvest year>.nc with a decoded `time` axis.
Run from the repo root:
    python -m src.download.chirps
    python -m src.download.chirps 2026    # one extra season (forecast year)
"""

import subprocess
import sys

import numpy as np
import pandas as pd
import xarray as xr

from src.config import RAW, have

BASE = ("https://iridl.ldeo.columbia.edu/SOURCES/.UCSB/.CHIRPS/.v2p0/.daily-improved/.global/.0p05/.prcp/"
        "X/69.3/75.4/RANGEEDGES/Y/27.6/34.1/RANGEEDGES/T/({start})/({end})/RANGEEDGES/data.nc")
OUT = RAW / "chirps"
YEARS = range(2008, 2026)
UNIX_JD = 2440587.5  # Julian day of 1970-01-01 00:00


def main(years=YEARS) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for y in years:
        path = OUT / f"chirps_{y}.nc"
        if have(path):
            print(f"skip   {path.name}")
            continue
        tmp = OUT / f"chirps_{y}.raw.nc"
        url = BASE.format(start=f"1%20Oct%20{y - 1}", end=f"31%20Mar%20{y}")
        subprocess.run(["curl", "-fsS", "--retry", "5", "--retry-all-errors", "-m", "600",
                        "-o", str(tmp), url], check=True)
        with xr.open_dataset(tmp, decode_times=False) as d:
            days = np.floor(d.T.values.astype("float64") - UNIX_JD)
            d = d.assign_coords(T=pd.to_datetime(days, unit="D")).rename(T="time", X="lon", Y="lat").load()
        n_exp = (pd.Timestamp(f"{y}-03-31") - pd.Timestamp(f"{y - 1}-10-01")).days + 1
        if d.sizes["time"] != n_exp:
            raise RuntimeError(f"{y}: {d.sizes['time']} days, expected {n_exp}")
        d.to_netcdf(path)
        tmp.unlink()
        print(f"ok     {path.name} ({d.sizes['time']} days, "
              f"{d.time.values[0].astype('M8[D]')} to {d.time.values[-1].astype('M8[D]')})", flush=True)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or YEARS)
