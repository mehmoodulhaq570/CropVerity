"""Request and download MODIS MOD13Q1 v061 NDVI over Punjab via NASA AppEEARS.

250 m, 16-day composites, layers NDVI + pixel_reliability (QA), GeoTIFF in
geographic coordinates. One date range per wheat season, 16 Oct - 7 Apr,
harvest years 2008-2025. Composites that end after 31 March are filtered
out later (feature step), not here.

Login: Earthdata credentials from ~/_netrc (machine urs.earthdata.nasa.gov).
Run from the repo root:
    python -m src.download.ndvi_appeears submit    # once; saves task id
    python -m src.download.ndvi_appeears status
    python -m src.download.ndvi_appeears download  # when status is done
One extra season (e.g. the 2026 forecast) goes to RAW/ndvi_<year>/:
    python -m src.download.ndvi_appeears submit 2026   # then status/download 2026
"""

import json
import netrc
import sys
import time
from pathlib import Path

import geopandas as gpd
import requests

from src.config import PROCESSED, RAW, have, secret

API = "https://appeears.earthdatacloud.nasa.gov/api"
OUT = RAW / "ndvi"
TASK = OUT / "task.json"
YEARS = range(2008, 2026)  # harvest years
TASK_NAME = "punjab_wheat_ndvi_2008_2025"
LAYERS = ["_250m_16_days_NDVI", "_250m_16_days_pixel_reliability"]


def login() -> dict:
    user, pw = secret("EARTHDATA_USER"), secret("EARTHDATA_PASSWORD")
    if not user:
        rc = next(p for p in (Path.home() / "_netrc", Path.home() / ".netrc") if p.exists())
        user, _, pw = netrc.netrc(rc).authenticators("urs.earthdata.nasa.gov")
    r = requests.post(f"{API}/login", auth=(user, pw), timeout=60)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def area() -> dict:
    g = gpd.read_file(PROCESSED / "punjab_districts_36.gpkg")
    # Small buffer so edge pixels are included; simplify to keep the request small.
    shape = g.union_all().buffer(0.01).simplify(0.005)
    return json.loads(gpd.GeoSeries([shape], crs=4326).to_json())


def task_id() -> str | None:
    if secret("APPEEARS_TASK_ID"):
        return secret("APPEEARS_TASK_ID")
    return json.loads(TASK.read_text())["task_id"] if TASK.exists() else None


def submit() -> None:
    if task_id():
        sys.exit(f"already submitted: {task_id()}")
    task = {
        "task_type": "area",
        "task_name": TASK_NAME,
        "params": {
            "dates": [{"startDate": f"10-16-{y - 1}", "endDate": f"04-07-{y}"} for y in YEARS],
            "layers": [{"product": "MOD13Q1.061", "layer": l} for l in LAYERS],
            "output": {"format": {"type": "geotiff"}, "projection": "geographic"},
            "geo": area(),
        },
    }
    r = requests.post(f"{API}/task", json=task, headers=login(), timeout=120)
    r.raise_for_status()
    OUT.mkdir(parents=True, exist_ok=True)
    TASK.write_text(json.dumps(r.json(), indent=2))
    print("submitted:", r.json())


def status() -> str:
    tid = task_id()
    r = requests.get(f"{API}/task/{tid}", headers=login(), timeout=60)
    r.raise_for_status()
    s = r.json()["status"]
    print(tid, s)
    return s


def download() -> None:
    tid = task_id()
    head = login()
    files = requests.get(f"{API}/bundle/{tid}", headers=head, timeout=120).json()["files"]
    tifs = [f for f in files if f["file_name"].endswith(".tif")]
    print(f"{len(files)} files, {len(tifs)} GeoTIFFs, {sum(f['file_size'] for f in files) / 2**30:.2f} GB")
    OUT.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(files, 1):
        path = OUT / Path(f["file_name"]).name
        if have(path, f["file_size"]):
            continue
        for attempt in range(5):
            try:
                with requests.get(f"{API}/bundle/{tid}/{f['file_id']}", headers=head,
                                  stream=True, timeout=300) as r:
                    r.raise_for_status()
                    with open(path, "wb") as out:
                        for chunk in r.iter_content(1 << 20):
                            out.write(chunk)
                break
            except requests.RequestException as e:
                print(f"  retry {attempt + 1} {path.name}: {e}", flush=True)
                time.sleep(10)
        else:
            raise RuntimeError(f"failed: {path.name}")
        if i % 25 == 0:
            print(f"  {i}/{len(files)}", flush=True)
    # Marker for the build-features workflow: every bundle file is present.
    (OUT / "download_complete.json").write_text(json.dumps({"task_id": tid, "files": len(files)}))
    print("download complete")


def cloud() -> None:
    """For the scheduled job: submit if needed, download once NASA is done."""
    if not task_id():
        submit()
    if status() == "done":
        download()


def use_year(year: int) -> None:
    """One extra season (forecast year) in its own folder: RAW/ndvi_<year>/."""
    global OUT, TASK, YEARS, TASK_NAME
    OUT = RAW / f"ndvi_{year}"
    TASK = OUT / "task.json"
    YEARS = [year]
    TASK_NAME = f"punjab_wheat_ndvi_{year}"


if __name__ == "__main__":
    if len(sys.argv) > 2:
        use_year(int(sys.argv[2]))
    {"submit": submit, "status": status, "download": download, "cloud": cloud}[sys.argv[1]]()
