"""Step B (flood maps): share of cropland under water in each district, Aug-Sep of each
monsoon 2007-2025, from MODIS MOD09A1 (src.download.flood_appeears).

Per 8-day composite and 500 m pixel:
    clear   state QA cloud bits (0-1) = 00 and no cloud shadow (bit 2); valid reflectance
    water   MNDWI = (green - SWIR) / (green + SWIR) > 0 and NIR < 0.15 (open water; a green
            rice canopy has high NIR, so normal paddies do not count)
Per monsoon and pixel: water if water in any clear composite; no clear composite = no data.
Per district: cropland-weighted share of pixels with water (`water_share`, %), and
`clear_share` = cropland share with at least one clear composite.
`excess_water` = water_share minus the district's median over earlier monsoons (at least
3), so rivers and lakes that are always there cancel out. Past-only by construction.
The wheat season after monsoon m is harvest year m + 1 (column `season`).

Output: PROCESSED/flood_district_monsoon.csv
Run from the repo root:
    python -m src.features.flood
"""

import re
from collections import defaultdict

import numpy as np
import pandas as pd
import rasterio

from src.config import PROCESSED, RAW
from src.features.grid import district_mean, district_weights

SRC = RAW / "flood_mod09"
FILL = -28672


def files() -> dict:
    """{(year, doy): {layer: path}}"""
    out = defaultdict(dict)
    for f in SRC.glob("*.tif"):
        m = re.search(r"(sur_refl_b0[246]|sur_refl_state_500m)_doy(\d{4})(\d{3})", f.name)
        if m:
            out[(int(m.group(2)), int(m.group(3)))][m.group(1)] = f
    return out


def read(path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with rasterio.open(path) as s:
        a = s.read(1)
        t = s.transform
    lon = t.c + (np.arange(a.shape[1]) + 0.5) * t.a
    lat = t.f + (np.arange(a.shape[0]) + 0.5) * t.e
    return a, lon, lat


def composite(layers: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Water (1), dry (0), no data (nan) for one composite."""
    nir, lon, lat = read(layers["sur_refl_b02"])
    green, _, _ = read(layers["sur_refl_b04"])
    swir, _, _ = read(layers["sur_refl_b06"])
    qa, _, _ = read(layers["sur_refl_state_500m"])
    qa = qa.astype(np.uint16)
    clear = ((qa & 0b11) == 0) & ((qa >> 2) & 1 == 0)
    valid = clear & (nir != FILL) & (green != FILL) & (swir != FILL) & (green + swir > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mndwi = (green.astype(float) - swir) / (green.astype(float) + swir)
    water = (mndwi > 0) & (nir < 1500)
    return np.where(valid, water.astype(float), np.nan), lon, lat


def main() -> None:
    comp = files()
    years = sorted({y for y, _ in comp})
    rows, W = [], None
    for y in years:
        keys = sorted(k for k in comp if k[0] == y and len(comp[k]) == 4)
        ever = None
        for k in keys:
            w, lon, lat = composite(comp[k])
            ever = w if ever is None else np.fmax(ever, w)   # fmax: nan only if both nan
        if W is None:
            names, W = district_weights(lon, lat)
        share, _ = district_mean(W, ever[None])
        clear, _ = district_mean(W, (~np.isnan(ever)).astype(float)[None])
        for i, n in enumerate(names):
            rows.append({"district": n, "monsoon": y, "season": y + 1, "composites": len(keys),
                         "water_share": share[0, i] * 100, "clear_share": clear[0, i] * 100})
        print(f"{y}: {len(keys)} composites, Punjab mean water {np.nanmean(share) * 100:.1f}%", flush=True)
    out = pd.DataFrame(rows).sort_values(["district", "monsoon"])
    out["excess_water"] = out.water_share - out.groupby("district").water_share.transform(
        lambda s: s.shift(1).expanding(min_periods=3).median())
    out.to_csv(PROCESSED / "flood_district_monsoon.csv", index=False, float_format="%.3f")
    print(f"wrote {len(out)} rows")


if __name__ == "__main__":
    main()
