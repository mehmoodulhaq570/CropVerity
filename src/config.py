"""Project paths and small shared helpers.

Raw data goes in data/raw/ inside the repo by default (gitignored).
Set the CROP_DATA_DIR environment variable to use another location.
Processed tables are small and stay in the repo under data/processed/.

In the cloud download job (GitHub Actions) files already uploaded to Google
Drive are listed in RAW/.remote_manifest.json, so they are not downloaded again.
"""

import json
import os
from functools import cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

DATA_DIR = Path(os.environ.get("CROP_DATA_DIR", REPO / "data"))
RAW = DATA_DIR / "raw"
PROCESSED = REPO / "data" / "processed"


@cache
def _remote() -> dict[str, int]:
    """{path relative to RAW: size} from `rclone lsjson -R` output, if present."""
    f = RAW / ".remote_manifest.json"
    if not f.exists():
        return {}
    return {e["Path"]: e["Size"] for e in json.loads(f.read_text() or "[]")}


def have(path: Path, size: int | None = None) -> bool:
    """True if `path` exists locally or in the remote copy (with matching size, if given)."""
    if path.exists() and (size is None or path.stat().st_size == size):
        return True
    rel = path.relative_to(RAW).as_posix() if path.is_relative_to(RAW) else None
    return rel in _remote() and (size is None or _remote()[rel] == size)


def secret(name: str) -> str | None:
    """Read a credential from the environment (set from GitHub secrets in the cloud job)."""
    return os.environ.get(name) or None
