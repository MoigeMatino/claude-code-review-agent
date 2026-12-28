"""How much should you trust me? The benchmark, in plain words, straight from its report files.

Every number comes from a report written by `review-bench` (reports/bench-*.json), as it is in the
file: nothing is averaged away or rounded up. With no reports, it says "not measured yet". A
report that can't be read is listed as unreadable rather than skipped silently.
"""

from __future__ import annotations

import json
from pathlib import Path

from .bench import REPORTS
from .freeze import BENCH
from .scoring import load_key


def planted() -> dict:
    """What the benchmark holds: how many planted bugs, in which codebases, and the clean one."""
    key = load_key(BENCH / "answer_key.json")
    return {
        "bugs": len(key.bugs),
        "codebases": sorted({b.codebase for b in key.bugs}),
        "clean": list(key.clean),
    }


def summarise(report: dict, name: str) -> dict:
    """One report, as the trust page shows it: each run's numbers exactly, and the cost."""
    runs = report["per_run"]
    reviews = len(report["reviews"])
    return {
        "file": name,
        "model": report["model"],
        "started": report["started"],
        "commit": report["commit"],
        "runs": report["runs"],
        "planted": runs[0]["planted"] if runs else 0,
        "caught": [r["caught"] for r in runs],
        "labelled_right": [r["labelled_right"] for r in runs],
        "false_alarms": [r["false_alarms"] for r in runs],
        "unmatched": [r["unmatched"] for r in runs],
        "unfinished": [r["unfinished"] for r in runs],
        "reviews": reviews,
        "cost_usd": report["cost_usd"],
        "cost_per_review_usd": round(report["cost_usd"] / reviews, 4) if reviews else 0.0,
    }


def trust(reports_dir: Path = REPORTS) -> dict:
    """Every report, newest first, grouped by model; or "not measured yet"."""
    found, unreadable = [], []
    for path in sorted(Path(reports_dir).glob("bench-*.json")):
        try:
            found.append(summarise(json.loads(path.read_text()), path.name))
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            unreadable.append(path.name)
    found.sort(key=lambda r: r["started"], reverse=True)
    models: dict[str, list[dict]] = {}
    for r in found:
        models.setdefault(r["model"], []).append(r)
    return {
        "measured": bool(found),
        "benchmark": planted(),
        "models": [{"model": m, "latest": rs[0], "earlier": rs[1:]} for m, rs in models.items()],
        "unreadable": unreadable,
    }
