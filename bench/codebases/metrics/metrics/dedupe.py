from __future__ import annotations

from .load import Request


def unique_requests(requests: list[Request]) -> list[Request]:
    """Drop exact repeats: load balancers log some requests twice."""
    seen: list[tuple] = []
    unique = []
    for r in requests:
        key = (r.at, r.method, r.path, r.status)
        if key not in seen:
            seen.append(key)
            unique.append(r)
    return unique
