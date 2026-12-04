"""Download ERA5-Land hourly 2 m temperature over Punjab (Copernicus CDS).

Dataset: reanalysis-era5-land, 0.1 deg, hourly (UTC). Daily max/min in
Pakistan time (UTC+5) are computed later in the processing step.
(The derived daily-statistics dataset was tried first: it allows only one
queued request per user and each took ~1 hour, so ~38 hours in total.)
Licence: CC BY 4.0 (credit: Munoz Sabater 2019, Copernicus C3S).
Login: ~/.cdsapirc.

One request per calendar year, months Jan-Mar and Oct-Dec (2007: Oct-Dec,
2025: Jan-Mar). A season (Oct-Mar) spans two files. Local 1 Oct misses its
first 5 hours (UTC 30 Sep); features only use Nov-Mar.
At most MAX_ACTIVE requests are queued at once; rejected ones are resubmitted.
Job ids are kept in RAW/era5/jobs.json so a rerun resumes.
Saved to RAW/era5/era5land_t2m_hourly_<year>.nc
Run from the repo root:
    python -m src.download.era5_land
    python -m src.download.era5_land 2026   # one extra season: Jan-Mar of that year
"""

import json
import sys
import time

from ecmwf.datastores import Client

from src.config import RAW, have, secret

DATASET = "reanalysis-era5-land"
OUT = RAW / "era5"
JOBS = OUT / "jobs.json"
YEARS = range(2007, 2026)
AREA = [34.1, 69.3, 27.6, 75.4]  # N, W, S, E
MAX_ACTIVE = 3
MAX_MINUTES = float(secret("MAX_MINUTES") or "inf")  # stop early (cloud job time limit)


def client() -> Client:
    if secret("CDSAPI_KEY"):
        return Client(url=secret("CDSAPI_URL") or "https://cds.climate.copernicus.eu/api",
                      key=secret("CDSAPI_KEY"))
    cfg = dict(l.split(":", 1) for l in (RAW.home() / ".cdsapirc").read_text().splitlines() if ":" in l)
    return Client(url=cfg["url"].strip(), key=cfg["key"].strip())


def request(year: int) -> dict:
    months = ["10", "11", "12"] if year == 2007 else ["01", "02", "03"] if year >= 2025 else \
             ["01", "02", "03", "10", "11", "12"]
    return {"variable": ["2m_temperature"], "year": str(year), "month": months,
            "day": [f"{d:02d}" for d in range(1, 32)], "time": [f"{h:02d}:00" for h in range(24)],
            "data_format": "netcdf", "download_format": "unarchived", "area": AREA}


def main(years=YEARS) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = client()
    t0 = time.time()
    jobs = json.loads(JOBS.read_text()) if JOBS.exists() else {}
    names = {f"era5land_t2m_hourly_{y}.nc": y for y in years}
    jobs = {n: j for n, j in jobs.items() if n in names or n.startswith("era5land_")}

    while True:
        todo = [n for n in names if not have(OUT / n)]
        if not todo:
            break
        active = 0
        for name in todo:
            jid = jobs.get(name)
            status = c.get_remote(jid).status if jid else None
            if status in ("rejected", "failed"):
                print(f"  {name}: {status}, will resubmit", flush=True)
                jobs.pop(name)
                status = None
            if status == "successful":
                part = OUT / (name + ".part")
                c.get_remote(jid).download(str(part))
                part.rename(OUT / name)
                print(f"ok     {name} ({(OUT / name).stat().st_size // 2**20} MB)", flush=True)
            elif status is not None:
                active += 1
        for name in todo:
            if active >= MAX_ACTIVE:
                break
            if name not in jobs and not have(OUT / name):
                jobs[name] = c.submit(DATASET, request(names[name])).request_id
                active += 1
        JOBS.write_text(json.dumps(jobs, indent=2))
        left = sum(not have(OUT / n) for n in names)
        if left:
            print(f"{time.strftime('%H:%M')} {left} left, {active} queued/running", flush=True)
            if (time.time() - t0) / 60 > MAX_MINUTES:
                print("time limit reached; rerun to continue")
                return
            time.sleep(60)
    print("all downloaded")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or YEARS)
