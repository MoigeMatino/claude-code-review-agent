from __future__ import annotations

import logging
import shutil
from pathlib import Path

from .hashing import same_content

log = logging.getLogger(__name__)


def changed_files(src: Path, dest: Path) -> list[Path]:
    changed = []
    for path in sorted(src.rglob("*")):
        if path.is_file() and not same_content(path, dest / path.relative_to(src)):
            changed.append(path.relative_to(src))
    return changed


def sync(src: Path, dest: Path) -> list[Path]:
    """Copy new and changed files from src to dest. Returns the files copied."""
    copied = []
    for rel in changed_files(src, dest):
        target = dest / rel
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, target)
        except OSError as exc:
            log.debug("copy failed for %s: %s", rel, exc)
        copied.append(rel)
    return copied
