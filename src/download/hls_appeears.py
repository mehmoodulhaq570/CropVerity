"""Step C (sharper green-up): Sentinel-2 NDVI at sample cropland points via NASA AppEEARS.

Product: HLS Sentinel-2 (HLSS30 v2.0, 30 m, a view every 2-5 days with S2A+S2B).
Layers: NDVI from HLSS30_VI.020 and the Fmask cloud mask from HLSS30.020.
A point request returns only the values at the points, so the download is small.

Points: N_PER_DISTRICT random cells per district where the 250 m cropland mask is at
least MIN_CROP % cropland (fixed seed). Saved to PROCESSED/hls_points.csv.
Dates: 15 Oct - 10 Apr of harvest years 2017-2026.

Run from the repo root:
    python -m src.download.hls_appeears submit
    python -m src.download.hls_appeears status
    python -m src.download.hls_appeears download   # when status is done
"""

import json
import sys

import numpy as np
import pandas as pd
import requests

import src.download.ndvi_appeears as N
from src.config import PROCESSED, RAW
from src.features.grid import _mask

SEASONS = range(2017, 2027)
N_PER_DISTRICT = 25
MIN_CROP = 90
POINTS = PROCESSED / "hls_points.csv"


def points() -> pd.DataFrame:
    if POINTS.exists():
        return pd.read_csv(POINTS)
    names, ids, crop, lon, lat, t = _mask()
    frac = crop / ((abs(t.a) * 111.32 * np.cos(np.radians(lat)))[:, None] * (abs(t.e) * 110.574)) * 100
    rng = np.random.default_rng(0)
    rows = []
    for i, n in enumerate(names):
        r, c = np.nonzero((ids == i + 1) & (frac >= MIN_CROP))
        pick = rng.choice(len(r), size=min(N_PER_DISTRICT, len(r)), replace=False)
        for k, j in enumerate(pick):
            rows.append({"id": f"{i:02d}_{k:02d}", "district": n,
                         "latitude": round(float(lat[r[j]]), 6), "longitude": round(float(lon[c[j]]), 6)})
    out = pd.DataFrame(rows)
    out.to_csv(POINTS, index=False)
    return out


def submit() -> None:
    if N.task_id():
        sys.exit(f"already submitted: {N.task_id()}")
    p = points()
    task = {
        "task_type": "point",
        "task_name": "punjab_wheat_hls_points_2017_2026",
        "params": {
            "dates": [{"startDate": f"10-15-{y - 1}", "endDate": f"04-10-{y}"} for y in SEASONS],
            "layers": [{"product": "HLSS30_VI.020", "layer": "NDVI"},
                       {"product": "HLSS30.020", "layer": "Fmask"}],
            "coordinates": [{"id": r.id, "category": r.district, "latitude": r.latitude,
                             "longitude": r.longitude} for r in p.itertuples()],
        },
    }
    r = requests.post(f"{N.API}/task", json=task, headers=N.login(), timeout=120)
    if not r.ok:
        sys.exit(f"{r.status_code}: {r.text}")
    N.OUT.mkdir(parents=True, exist_ok=True)
    N.TASK.write_text(json.dumps(r.json(), indent=2))
    print(f"submitted {len(p)} points:", r.json())


if __name__ == "__main__":
    N.OUT = RAW / "hls_points"
    N.TASK = N.OUT / "task.json"
    {"submit": submit, "status": N.status, "download": N.download}[sys.argv[1]]()
