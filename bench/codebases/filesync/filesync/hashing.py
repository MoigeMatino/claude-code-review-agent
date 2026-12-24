from __future__ import annotations

import hashlib
from pathlib import Path


def file_digest(path: Path) -> str:
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha256(data).hexdigest()


def same_content(a: Path, b: Path) -> bool:
    if not b.exists() or a.stat().st_size != b.stat().st_size:
        return False
    return file_digest(a) == file_digest(b)
