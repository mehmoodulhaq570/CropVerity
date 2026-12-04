"""MODIS NDVI features per district and season, over cropland only.

Input: AppEEARS GeoTIFFs in RAW/ndvi/ (MOD13Q1.061, 16-day composites), one
NDVI and one pixel_reliability file per composite, named ..._doyYYYYDDD...tif.
Pixels kept: reliability 0 (good) or 1 (marginal); 2 snow, 3 cloud dropped.
A district value needs at least MIN_COVER of its cropland weight to be valid.

Season = harvest year y. A composite counts if it starts on or after 1 Nov
(y-1) and ends on or before 31 Mar y (the data cutoff). The composite that
starts 22 Mar (ends 6 Apr) is therefore left out.
Features: ndvi_nov ... ndvi_mar (mean of composites by mid-date month),
ndvi_peak (season maximum), ndvi_n (composites used).

Outputs:
    PROCESSED/ndvi_district_composite.csv  (district x composite, for later use)
    PROCESSED/ndvi_district_season.csv
Run from the repo root:
    python -m src.features.ndvi
    python -m src.features.ndvi --year 2026   # RAW/ndvi_2026/ -> PROCESSED/forecast_2026/
"""

import re
import sys

import numpy as np
import pandas as pd
import rasterio

from src.config import PROCESSED, RAW
from src.features.grid import district_mean, district_weights

NDVI_DIR = RAW / "ndvi"
OUT_COMP = PROCESSED / "ndvi_district_composite.csv"
OUT = PROCESSED / "ndvi_district_season.csv"
MIN_COVER = 0.3
MONTHS = {11: "nov", 12: "dec", 1: "jan", 2: "feb", 3: "mar"}
DOY = re.compile(r"doy(\d{7})")


def read(path) -> tuple[np.ndarray, rasterio.Affine, tuple]:
    with rasterio.open(path) as s:
        a = s.read(1).astype("float64")
        nodata = s.nodata
        scale = s.scales[0] if s.scales and s.scales[0] not in (None, 1.0) else None
        return a, s.transform, s.shape, nodata, scale


def pairs() -> dict[pd.Timestamp, tuple]:
    out: dict = {}
    for f in NDVI_DIR.glob("*.tif"):
        m = DOY.search(f.name)
        if not m:
            continue
        start = pd.to_datetime(m.group(1), format="%Y%j")
        kind = "qa" if "pixel_reliability" in f.name else "ndvi" if "NDVI" in f.name else None
        if kind:
            out.setdefault(start, {})[kind] = f
    return {k: (v["ndvi"], v["qa"]) for k, v in sorted(out.items()) if len(v) == 2}


def composite_table() -> pd.DataFrame:
    comps = pairs()
    if not comps:
        sys.exit(f"no NDVI GeoTIFF pairs in {NDVI_DIR}")
    W = names = None
    rows = []
    for start, (fn, fq) in comps.items():
        ndvi, t, shape, nodata, scale = read(fn)
        qa, *_ = read(fq)
        if nodata is not None:
            ndvi[ndvi == nodata] = np.nan
        if scale is None and np.nanmax(np.abs(ndvi)) > 1.5:  # raw integers, MOD13Q1 scale 0.0001
            scale = 0.0001
        if scale:
            ndvi *= scale
        ndvi[(qa < 0) | (qa > 1) | (ndvi < -0.2) | (ndvi > 1)] = np.nan
        if W is None:
            lon = t.c + (np.arange(shape[1]) + 0.5) * t.a
            lat = t.f + (np.arange(shape[0]) + 0.5) * t.e
            names, W, grid = *district_weights(lon, lat), (t, shape)
        elif (t, shape) != grid:
            raise ValueError(f"{fn.name}: grid differs from the first composite")
        mean, cover = district_mean(W, ndvi[None])
        for i, name in enumerate(names):
            rows.append({"district": name, "start": start, "ndvi": mean[0, i], "cover": cover[0, i]})
    df = pd.DataFrame(rows)
    df.loc[df.cover < MIN_COVER, "ndvi"] = np.nan
    return df


def season_table(comp: pd.DataFrame) -> pd.DataFrame:
    c = comp.copy()
    c["end"] = c.start + pd.Timedelta(days=15)
    c["mid"] = c.start + pd.Timedelta(days=8)
    c["year"] = np.where(c.start.dt.month >= 10, c.start.dt.year + 1, c.start.dt.year)
    season_start = pd.to_datetime((c.year - 1).astype(str) + "-11-01")
    cutoff = pd.to_datetime(c.year.astype(str) + "-03-31")
    c = c[(c.start >= season_start) & (c.end <= cutoff)]
    c["month"] = c.mid.dt.month.map(MONTHS)
    monthly = c.pivot_table(index=["district", "year"], columns="month", values="ndvi", aggfunc="mean")
    monthly = monthly.reindex(columns=list(MONTHS.values())).add_prefix("ndvi_")
    agg = c.groupby(["district", "year"]).ndvi.agg(ndvi_peak="max", ndvi_n="count")
    return monthly.join(agg).reset_index()


def main() -> None:
    global NDVI_DIR, OUT_COMP, OUT
    if "--year" in sys.argv:
        y = sys.argv[sys.argv.index("--year") + 1]
        NDVI_DIR = RAW / f"ndvi_{y}"
        OUT_COMP = PROCESSED / f"forecast_{y}" / "ndvi_district_composite.csv"
        OUT = PROCESSED / f"forecast_{y}" / "ndvi_district_season.csv"
        OUT.parent.mkdir(exist_ok=True)
    comp = composite_table()
    comp.to_csv(OUT_COMP, index=False, float_format="%.4f")
    season = season_table(comp)
    season.to_csv(OUT, index=False, float_format="%.4f")
    print(f"{OUT_COMP.name}: {comp.start.nunique()} composites; "
          f"{(comp.ndvi.isna()).mean() * 100:.1f}% district values missing (cloud/QA)")
    print(f"{OUT.name}: {len(season)} rows")
    print(season.drop(columns="district").groupby("year").mean().round(3).to_string())


if __name__ == "__main__":
    main()
