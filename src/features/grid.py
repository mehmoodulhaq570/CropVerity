"""District weights over cropland for any regular lon/lat grid.

`district_weights(lon, lat)` returns a (36 x n_cells) matrix W. Each row sums
to 1 and gives the share of that district's cropland that falls in each grid
cell, so `W @ values` is a cropland-weighted district mean.

Built from data/processed/cropland_frac_250m.tif (% cropland on a 0.0025 deg
grid) and the 36 district polygons:
- coarse grids (CHIRPS 0.05, ERA5 0.1 deg): every 0.0025 deg cell adds its
  cropland area to the coarse cell that contains it;
- fine grids (MODIS ~0.0021 deg): every grid cell takes the cropland
  fraction and district of the 0.0025 deg cell that contains its centre.
"""

from functools import cache

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy import sparse

from src.config import PROCESSED

MASK = PROCESSED / "cropland_frac_250m.tif"
DIST = PROCESSED / "punjab_districts_36.gpkg"


@cache
def _mask():
    d = gpd.read_file(DIST)
    with rasterio.open(MASK) as src:
        frac = src.read(1).astype("float64")
        t = src.transform
        ids = rasterize(((g, i + 1) for i, g in enumerate(d.geometry)), out_shape=frac.shape,
                        transform=t, fill=0, dtype="int16")
    frac[frac > 100] = 0
    ny, nx = frac.shape
    lon = t.c + (np.arange(nx) + 0.5) * t.a
    lat = t.f + (np.arange(ny) + 0.5) * t.e
    cell_km2 = (abs(t.a) * 111.32 * np.cos(np.radians(lat)))[:, None] * (abs(t.e) * 110.574)
    crop_km2 = frac / 100 * cell_km2
    return list(d.district), ids, crop_km2, lon, lat, t


def _edges(c: np.ndarray) -> tuple[float, float]:
    """Grid start edge and step from cell-centre coordinates (any order)."""
    step = float(c[1] - c[0])
    return float(c[0] - step / 2), step


def district_weights(lon: np.ndarray, lat: np.ndarray) -> tuple[list[str], sparse.csr_matrix]:
    """Weights for a grid with cell-centre coordinates `lon` (x) and `lat` (y).

    Cells are numbered row-major over (lat, lon), matching `values.reshape(-1)`
    for arrays shaped (len(lat), len(lon)).
    """
    names, ids, crop, mlon, mlat, t = _mask()
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    x0, dx = _edges(lon)
    y0, dy = _edges(lat)
    n = len(lat) * len(lon)

    if abs(dx) > abs(t.a):  # coarse target: aggregate mask cells into it
        col = np.floor((mlon - x0) / dx).astype(int)
        row = np.floor((mlat - y0) / dy).astype(int)
        R, C = np.meshgrid(row, col, indexing="ij")
        ok = (ids > 0) & (crop > 0) & (R >= 0) & (R < len(lat)) & (C >= 0) & (C < len(lon))
        cell = R[ok] * len(lon) + C[ok]
        W = sparse.coo_matrix((crop[ok], (ids[ok] - 1, cell)), shape=(len(names), n)).tocsr()
    else:  # fine target: sample the mask at target cell centres
        mr = np.floor((lat - t.f) / t.e).astype(int)
        mc = np.floor((lon - t.c) / t.a).astype(int)
        R, C = np.meshgrid(mr, mc, indexing="ij")
        inside = (R >= 0) & (R < ids.shape[0]) & (C >= 0) & (C < ids.shape[1])
        Rc, Cc = np.clip(R, 0, ids.shape[0] - 1), np.clip(C, 0, ids.shape[1] - 1)
        did = np.where(inside, ids[Rc, Cc], 0).ravel()
        w = np.where(inside, crop[Rc, Cc], 0).ravel()
        ok = (did > 0) & (w > 0)
        W = sparse.coo_matrix((w[ok], (did[ok] - 1, np.flatnonzero(ok))), shape=(len(names), n)).tocsr()

    total = np.asarray(W.sum(axis=1)).ravel()
    if (total == 0).any():
        raise ValueError(f"no cropland weight for: {[names[i] for i in np.flatnonzero(total == 0)]}")
    return names, sparse.diags(1 / total) @ W


def district_mean(W: sparse.csr_matrix, values: np.ndarray) -> np.ndarray:
    """Cropland-weighted district means of `values` shaped (time, lat, lon).

    Missing values (NaN) are left out and the remaining weights rescaled.
    Returns (time, district) and the share of weight that had data.
    """
    v = values.reshape(values.shape[0], -1)
    valid = ~np.isnan(v)
    num = (W @ np.where(valid, v, 0).T).T
    cover = (W @ valid.T.astype(float)).T
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / cover, cover
