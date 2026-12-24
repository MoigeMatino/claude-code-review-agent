from __future__ import annotations

import sys
from pathlib import Path

from . import cache
from .dedupe import unique_requests
from .load import load
from .report import build_report


def run(log_path: Path, use_cache: bool = True):
    if use_cache and (cached := cache.get(log_path)) is not None:
        return cached
    report = build_report(unique_requests(load(log_path)))
    if use_cache:
        cache.put(log_path, report)
    return report


def main(argv: list[str]) -> int:
    report = run(Path(argv[0]))
    print(f"requests       {report.requests}")
    print(f"error rate     {report.error_rate:.2%}")
    print(f"mean latency   {report.mean_latency_ms:.1f} ms")
    print(f"p95 / p99      {report.p95_latency_ms:.1f} / {report.p99_latency_ms:.1f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
