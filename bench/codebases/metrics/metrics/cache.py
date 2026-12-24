from __future__ import annotations

import hashlib
import pickle
from pathlib import Path

CACHE_DIR = Path("/tmp/metrics-cache")


def _key(log_path: Path) -> Path:
    digest = hashlib.sha256(log_path.read_bytes()).hexdigest()[:16]
    return CACHE_DIR / f"{digest}.pkl"


def get(log_path: Path):
    path = _key(log_path)
    if path.exists():
        with open(path, "rb") as f:
            return pickle.load(f)
    return None


def put(log_path: Path, report) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    with open(_key(log_path), "wb") as f:
        pickle.dump(report, f)
