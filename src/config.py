"""Project paths.

Raw data goes in data/raw/ inside the repo by default (gitignored).
Set the CROP_DATA_DIR environment variable to use another location.
Processed tables are small and stay in the repo under data/processed/.
"""

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

DATA_DIR = Path(os.environ.get("CROP_DATA_DIR", REPO / "data"))
RAW = DATA_DIR / "raw"
PROCESSED = REPO / "data" / "processed"
