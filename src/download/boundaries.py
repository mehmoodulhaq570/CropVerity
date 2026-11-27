"""Download Pakistan admin boundaries (OCHA COD-AB, WFP, 2022) and build the
36-district Punjab layer.

Licence: CC BY-IGO (credit: OCHA / World Food Programme, via HDX).
Level 2 = districts. It has exactly the 36 districts used in this project
(before Murree, Talagang, Wazirabad, Kot Addu and Taunsa were split off).
geoBoundaries was rejected: its PAK ADM2 lacks Chiniot and Nankana Sahib.

Raw zip saved unchanged to RAW/boundaries/. Output:
    PROCESSED/punjab_districts_36.gpkg (column `district` = names used in the yield table)
Run from the repo root:
    python -m src.download.boundaries
"""

import subprocess
import zipfile

import geopandas as gpd
import pandas as pd

from src.config import PROCESSED, RAW, REPO, have

URL = ("https://data.humdata.org/dataset/a64d1ff2-7158-48c7-887d-6af69ce21906/resource/"
       "d2752403-3c34-4e03-8b4e-3e55500ded10/download/pak_admin_boundaries.shp.zip")
RAWDIR = RAW / "boundaries"
ZIP = RAWDIR / "pak_admin_boundaries.shp.zip"
OUT = PROCESSED / "punjab_districts_36.gpkg"


def main() -> None:
    RAWDIR.mkdir(parents=True, exist_ok=True)
    if have(ZIP) and not ZIP.exists():
        print(f"skip   {ZIP.name} (in remote copy)")
        return
    if not ZIP.exists():
        # curl: same reason as wheat_yield.py (Windows certificate store).
        subprocess.run(["curl", "-fsSL", "-m", "600", "-o", str(ZIP), URL], check=True)
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(RAWDIR / "ocha", members=[n for n in z.namelist() if n.startswith("pak_admin2.")])

    g = gpd.read_file(RAWDIR / "ocha" / "pak_admin2.shp")
    g = g[g.adm1_name.str.contains("Punjab", case=False)]
    names = pd.read_csv(REPO / "data" / "district_mapping.csv", keep_default_na=False)
    name = dict(zip(names.raw_name, names.district))
    missing = set(g.adm2_name) - set(name)
    if missing:
        raise ValueError(f"add to district_mapping.csv: {sorted(missing)}")
    g = g.assign(district=g.adm2_name.map(name))[["district", "adm2_name", "adm2_pcode", "geometry"]]
    assert g.district.nunique() == 36, g.district.nunique()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.to_file(OUT, driver="GPKG")
    area = g.to_crs(32643).area / 1e4  # UTM 43N, ha
    print(f"{OUT.name}: {len(g)} districts, total {area.sum() / 1e6:.2f} Mha")


if __name__ == "__main__":
    main()
