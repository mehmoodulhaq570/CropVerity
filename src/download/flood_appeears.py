"""Step B (flood maps): MODIS MOD09A1 v061 surface reflectance over Punjab via NASA AppEEARS.

500 m, 8-day composites, 1 Aug - 30 Sep of each monsoon 2007-2025 (the floods that can
hit the wheat seasons 2008-2026). Layers: green (b04), NIR (b02), SWIR 1.6 um (b06) and
the 500 m state QA (clouds). Water detection is done later in src.features.flood.

Login and area as in src.download.ndvi_appeears.
Run from the repo root:
    python -m src.download.flood_appeears submit
    python -m src.download.flood_appeears status
    python -m src.download.flood_appeears download   # when status is done
"""

import json
import sys

import requests

import src.download.ndvi_appeears as N
from src.config import RAW

MONSOONS = range(2007, 2026)
LAYERS = ["sur_refl_b02", "sur_refl_b04", "sur_refl_b06", "sur_refl_state_500m"]


def submit() -> None:
    if N.task_id():
        sys.exit(f"already submitted: {N.task_id()}")
    task = {
        "task_type": "area",
        "task_name": "punjab_monsoon_water_2007_2025",
        "params": {
            "dates": [{"startDate": f"08-01-{y}", "endDate": f"09-30-{y}"} for y in MONSOONS],
            "layers": [{"product": "MOD09A1.061", "layer": l} for l in LAYERS],
            "output": {"format": {"type": "geotiff"}, "projection": "geographic"},
            "geo": N.area(),
        },
    }
    r = requests.post(f"{N.API}/task", json=task, headers=N.login(), timeout=120)
    if not r.ok:
        sys.exit(f"{r.status_code}: {r.text}")
    N.OUT.mkdir(parents=True, exist_ok=True)
    N.TASK.write_text(json.dumps(r.json(), indent=2))
    print("submitted:", r.json())


if __name__ == "__main__":
    N.OUT = RAW / "flood_mod09"
    N.TASK = N.OUT / "task.json"
    {"submit": submit, "status": N.status, "download": N.download}[sys.argv[1]]()
