from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Request:
    at: datetime
    method: str
    path: str
    status: int
    latency_ms: float | None


def parse_row(row: dict[str, str]) -> Request:
    latency = row.get("latency_ms", "").strip()
    return Request(
        at=datetime.fromisoformat(row["timestamp"]),
        method=row["method"].upper(),
        path=row["path"],
        status=int(row["status"]),
        latency_ms=float(latency) if latency else None,
    )


def load(path: Path) -> list[Request]:
    with open(path, newline="") as f:
        return [parse_row(row) for row in csv.DictReader(f)]
