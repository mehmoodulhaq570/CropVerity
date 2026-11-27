"""Download ESA WorldCover 2021 v200 (10 m land cover) tiles covering Punjab.

Licence: CC BY 4.0 (credit: ESA WorldCover project 2021, Zanaga et al. 2022).
Source: the Microsoft Planetary Computer copy (free SAS token, no account).
The ESA S3 bucket is the primary host, but HTTPS to it is reset on our network.
Tiles are 3 x 3 degrees (~100 MB), saved unchanged to RAW/worldcover/.
Run from the repo root:
    python -m src.download.worldcover
"""

import math
import time

import geopandas as gpd
import requests
import shapely

from src.config import PROCESSED, RAW, have

BASE = "https://ai4edataeuwest.blob.core.windows.net/esa-worldcover/v200/2021/map"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/ai4edataeuwest/esa-worldcover"
OUT = RAW / "worldcover"


def tiles() -> list[str]:
    u = gpd.read_file(PROCESSED / "punjab_districts_36.gpkg").union_all()
    x0, y0, x1, y1 = u.bounds
    out = []
    for la in range(math.floor(y0 / 3) * 3, math.ceil(y1 / 3) * 3, 3):
        for lo in range(math.floor(x0 / 3) * 3, math.ceil(x1 / 3) * 3, 3):
            if u.intersects(shapely.box(lo, la, lo + 3, la + 3)):
                out.append(f"N{la:02d}E{lo:03d}")
    return out


def fetch(url: str, part, tries: int = 10) -> None:
    """Stream to `part`, resuming after dropped connections."""
    for i in range(tries):
        have = part.stat().st_size if part.exists() else 0
        try:
            with requests.get(url, headers={"Range": f"bytes={have}-"}, stream=True, timeout=120) as r:
                if r.status_code == 416:  # already complete
                    return
                r.raise_for_status()
                total = int(r.headers["Content-Range"].split("/")[1])
                with open(part, "ab") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            if part.stat().st_size == total:
                return
        except requests.RequestException as e:
            print(f"  retry {i + 1}: {e}", flush=True)
        time.sleep(5)
    raise RuntimeError(f"failed after {tries} tries: {part.name}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    token = requests.get(TOKEN, timeout=60).json()["token"]
    for t in tiles():
        path = OUT / f"ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
        if have(path):
            print(f"skip   {path.name}")
            continue
        part = path.with_suffix(".part")
        fetch(f"{BASE}/{path.name}?{token}", part)
        part.rename(path)
        print(f"ok     {path.name} ({path.stat().st_size // 2**20} MB)", flush=True)


if __name__ == "__main__":
    main()
