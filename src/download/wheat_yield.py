"""Download raw wheat yield sources into RAW/wheat_yield/.

Files are saved unchanged. RAR packs are extracted into RAW/wheat_yield/pas/.
Run from the repo root:
    python -m src.download.wheat_yield
"""

import shutil
import subprocess
import urllib.request

from src.config import RAW, have

OUT = RAW / "wheat_yield"

ODP = "https://opendata.com.pk/dataset"
SOURCES = {
    # Pakistan Bureau of Statistics via Open Data Pakistan (2007-08 to 2019-20)
    "pbs_area_1000ha.csv": f"{ODP}/e6eaa63f-30c4-4d44-8e97-27d7dd35dd5f/resource/9b9f1869-834d-4fda-b9fc-5b6b73ac41b4/download/area-sown-production-and-yield-per-hectare-of-wheat-by-districts-punjab-area-1000-hectares.csv",
    "pbs_production_1000t.csv": f"{ODP}/d8455bce-a4ca-4ae9-bfab-9e6fbb03d6b6/resource/8f805abc-56c7-40d1-a2c1-708f31157479/download/area-sown-production-and-yield-per-hectare-of-wheat-by-districts-punjab-production-1000-matric-t.csv",
    "pbs_yield_kg_ha.csv": f"{ODP}/7026d1dc-d7db-454e-bac5-1916e3110866/resource/5871026e-1918-43b4-b7ba-7578bdcd4123/download/area-sown-production-and-yield-per-hectare-of-wheat-by-districts-punjab-yield-per-hectare-in-kg-.csv",
    # Punjab Agriculture Statistics yearbooks 2019-2025 via Open Data Pakistan
    "punjab_agri_stats_2019_2022.rar": f"{ODP}/66388db8-7a11-4cd4-a182-a0c63f0cc8f4/resource/93ce3509-0f69-4660-971e-a477c0b33c01/download/punjab-agriculture-statistics-2019-2022.rar",
    "punjab_agri_stats_2023_2025.rar": f"{ODP}/7f47cec3-9519-47f0-aec3-c913b06add70/resource/f7f3220d-4d41-4a8a-ba5e-e7adec015746/download/punjab-agriculture-statistics-2023-2025.rar",
    # Ministry of National Food Security, Wheat Policy Analysis 2023-24 (district annex 2012-13 to 2022-23)
    "api_wheat_policy_2023_24.pdf": "https://api.gov.pk/SiteImage/Policy/Wheat%20Policy%20Analysis%20For%202023-24%20Crop.pdf",
    # Crop Reporting Service Punjab, district wheat 2022-23 to 2024-25
    "crs_wheat_districtwise_2022_25.pdf": "https://agripunjab.gov.pk/system/files/Historical%20Data%20Wheat%20(Districtwise)%202022-25_0.pdf",
}


def fetch(url: str, path) -> None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "crop-yield-baseline/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    except urllib.error.URLError as e:
        # agripunjab.gov.pk fails Python's certificate check; Windows curl accepts it.
        if "CERTIFICATE_VERIFY_FAILED" not in str(e) or not shutil.which("curl"):
            raise
        subprocess.run(["curl", "-fsSL", "-m", "120", "-o", str(path), url], check=True)


def extract_rar(path) -> None:
    seven = shutil.which("7z")
    if not seven:
        print(f"  7z not found; extract {path.name} into pas/ by hand")
        return
    subprocess.run([seven, "e", "-y", f"-o{OUT / 'pas'}", str(path)], check=True, capture_output=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = OUT / name
        if have(path):
            print(f"skip   {name}")
            continue
        try:
            fetch(url, path)
            print(f"ok     {name} ({path.stat().st_size // 1024} KB)")
        except Exception as e:
            print(f"FAILED {name}: {e}")
            continue
        if path.suffix == ".rar":
            extract_rar(path)


if __name__ == "__main__":
    main()
