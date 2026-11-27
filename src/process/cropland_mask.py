"""Cropland fraction on a 0.0025 degree (~250 m) grid over Punjab.

WorldCover pixels are 1/12000 degree and tiles start on whole degrees, so each
output cell is an exact 30 x 30 block of 10 m pixels. Value = percent of the
block that is class 40 (cropland). Cells outside the 36 districts = 255.

Outputs:
    PROCESSED/cropland_frac_250m.tif   (uint8, 0-100, nodata 255, EPSG:4326)
    PROCESSED/district_cropland_ha.csv (cropland area per district, for checks)
Run from the repo root, after src.download.worldcover:
    python -m src.process.cropland_mask
"""

import math

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window

from src.config import PROCESSED, RAW

WC = RAW / "worldcover"
DIST = PROCESSED / "punjab_districts_36.gpkg"
OUT_TIF = PROCESSED / "cropland_frac_250m.tif"
OUT_CSV = PROCESSED / "district_cropland_ha.csv"

CELL = 0.0025
BLOCK = 30  # 10 m pixels per cell side
CROPLAND = 40
STRIP = 100  # output rows per read (= 3000 input rows)


def snap(v: float, up: bool) -> float:
    f = math.ceil if up else math.floor
    return round(f(v / CELL) * CELL, 6)


def main() -> None:
    d = gpd.read_file(DIST)
    x0, y0, x1, y1 = d.total_bounds
    X0, Y0, X1, Y1 = snap(x0, False), snap(y0, False), snap(x1, True), snap(y1, True)
    nx, ny = round((X1 - X0) / CELL), round((Y1 - Y0) / CELL)
    transform = from_origin(X0, Y1, CELL, CELL)
    frac = np.full((ny, nx), 255, dtype=np.uint8)

    for path in sorted(WC.glob("*_Map.tif")):
        with rasterio.open(path) as src:
            tx0, ty1 = src.transform.c, src.transform.f
            # overlap in output-cell coordinates
            c0 = max(0, round((tx0 - X0) / CELL)); c1 = min(nx, round((tx0 + 3 - X0) / CELL))
            r0 = max(0, round((Y1 - ty1) / CELL)); r1 = min(ny, round((Y1 - (ty1 - 3)) / CELL))
            if c0 >= c1 or r0 >= r1:
                continue
            col_in = round((X0 + c0 * CELL - tx0) / CELL) * BLOCK
            for r in range(r0, r1, STRIP):
                rr = min(STRIP, r1 - r)
                row_in = round((ty1 - (Y1 - r * CELL)) / CELL) * BLOCK
                a = src.read(1, window=Window(col_in, row_in, (c1 - c0) * BLOCK, rr * BLOCK))
                crop = (a == CROPLAND).reshape(rr, BLOCK, c1 - c0, BLOCK).mean(axis=(1, 3))
                frac[r:r + rr, c0:c1] = np.round(crop * 100).astype(np.uint8)
        print(f"done   {path.name}", flush=True)

    # Keep only cells whose centre is inside a district; keep district ids for the check.
    ids = rasterize(((g, i + 1) for i, g in enumerate(d.geometry)), out_shape=(ny, nx),
                    transform=transform, fill=0, dtype="int16")
    frac[ids == 0] = 255
    missing = (frac == 255) & (ids > 0)
    if missing.any():
        raise RuntimeError(f"{missing.sum()} district cells have no WorldCover data; tile missing?")

    with rasterio.open(OUT_TIF, "w", driver="GTiff", height=ny, width=nx, count=1, dtype="uint8",
                       crs="EPSG:4326", transform=transform, nodata=255, compress="deflate") as dst:
        dst.write(frac, 1)

    # Cropland area per district (cell area shrinks with latitude).
    lat = Y1 - (np.arange(ny) + 0.5) * CELL
    cell_ha = (CELL * 111_320 * np.cos(np.radians(lat))) * (CELL * 110_574) / 1e4
    area = np.where(frac <= 100, frac / 100, 0) * cell_ha[:, None]
    ha = np.bincount(ids.ravel(), weights=area.ravel(), minlength=len(d) + 1)[1:]
    tot = np.bincount(ids.ravel(), weights=np.broadcast_to(cell_ha[:, None], ids.shape).ravel(),
                      minlength=len(d) + 1)[1:]
    out = pd.DataFrame({"district": d.district, "district_ha": tot, "cropland_ha": ha})
    out["cropland_pct"] = out.cropland_ha / out.district_ha * 100
    out.to_csv(OUT_CSV, index=False, float_format="%.1f")
    print(f"{OUT_TIF.name}: {nx} x {ny} cells; Punjab cropland {ha.sum() / 1e6:.2f} Mha "
          f"of {tot.sum() / 1e6:.2f} Mha")


if __name__ == "__main__":
    main()
