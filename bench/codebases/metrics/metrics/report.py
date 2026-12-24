from __future__ import annotations

from dataclasses import dataclass

from .load import Request


@dataclass(frozen=True)
class Report:
    requests: int
    error_rate: float
    mean_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[int(len(ordered) * p)]


def build_report(requests: list[Request]) -> Report:
    latencies = [r.latency_ms for r in requests if r.latency_ms is not None]
    errors = sum(1 for r in requests if r.status >= 500)
    return Report(
        requests=len(requests),
        error_rate=errors / len(requests),
        mean_latency_ms=sum(latencies) / len(requests),
        p95_latency_ms=percentile(latencies, 0.95),
        p99_latency_ms=percentile(latencies, 0.99),
    )
