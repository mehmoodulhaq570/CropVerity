"""Is all raw data needed for the features in Google Drive? Used by the
build-features workflow to decide whether to run.

Reads an `rclone lsjson -R` listing of the Drive raw folder. Complete means:
18 CHIRPS seasons, 19 ERA5-Land years, and the NDVI download marker.
Prints ready=true/false and a hash of the listed files, and writes both to
$GITHUB_OUTPUT when running on GitHub Actions.
Run:
    python -m src.features.check_raw <listing.json>
"""

import hashlib
import json
import os
import sys

from src.config import PROCESSED

NEED = {
    "chirps": {f"chirps/chirps_{y}.nc" for y in range(2008, 2026)},
    "era5": {f"era5/era5land_t2m_hourly_{y}.nc" for y in range(2007, 2026)},
    "ndvi": {"ndvi/download_complete.json"},
}
META = PROCESSED / "model_table.meta.json"


def main() -> None:
    listing = json.loads(open(sys.argv[1]).read() or "[]")
    have = {e["Path"]: e["Size"] for e in listing}
    missing = {k: sorted(v - set(have)) for k, v in NEED.items()}
    for k, v in missing.items():
        print(f"{k}: {len(NEED[k]) - len(v)}/{len(NEED[k])}" + (f", missing e.g. {v[0]}" if v else ""))
    used = sorted((p, s) for p, s in have.items() if p.split("/")[0] in NEED and not p.endswith(".json"))
    digest = hashlib.sha256(json.dumps(used).encode()).hexdigest()[:16]
    ready = not any(missing.values())
    built = json.loads(META.read_text()).get("raw_hash") if META.exists() else None
    if ready and built == digest:
        print("model table already built from this data")
        ready = False
    print(f"ready={str(ready).lower()} hash={digest}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"ready={str(ready).lower()}\nhash={digest}\n")


if __name__ == "__main__":
    main()
