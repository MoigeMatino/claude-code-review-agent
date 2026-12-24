"""Fingerprints of the answer key and the benchmark codebases (issue #6).

The key's line numbers only mean something while the code they point at is unchanged, so both
are frozen. bench/frozen.json records the fingerprints; tests/test_frozen.py fails if either
changes. Changing them is allowed only with a reason in the build log, and every earlier run is
then re-scored.

    uv run python -m review_agent.freeze          # print the current fingerprints
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent / "bench"
SKIP = {"__pycache__", ".pytest_cache"}


def key_fingerprint(bench: Path = BENCH) -> str:
    return hashlib.sha256((bench / "answer_key.json").read_bytes()).hexdigest()


def codebases_fingerprint(bench: Path = BENCH) -> str:
    """One hash over every file's path and bytes, in a fixed order."""
    digest = hashlib.sha256()
    root = bench / "codebases"
    files = sorted(
        p
        for p in root.rglob("*")
        if p.is_file() and not SKIP.intersection(p.parts) and p.suffix != ".pyc"
    )
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return digest.hexdigest()


def current(bench: Path = BENCH) -> dict:
    return {
        "answer_key_sha256": key_fingerprint(bench),
        "codebases_sha256": codebases_fingerprint(bench),
    }


if __name__ == "__main__":
    print(json.dumps(current(), indent=2))
