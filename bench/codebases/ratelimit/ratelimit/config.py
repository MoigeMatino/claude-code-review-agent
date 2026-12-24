from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

PER_SECONDS = {"second": 1.0, "minute": 60.0, "hour": 3600.0}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Limit:
    requests: int
    per_seconds: float

    @property
    def rate(self) -> float:
        return self.requests / self.per_seconds


def parse_limit(text: str) -> Limit:
    """Parse '60/minute' into Limit(60, 60.0)."""
    count, sep, unit = text.strip().partition("/")
    if not sep or unit.strip() not in PER_SECONDS:
        raise ConfigError(f"expected N/second, N/minute or N/hour, got {text!r}")
    try:
        requests = int(count)
    except ValueError:
        raise ConfigError(f"not a whole number of requests: {count!r}") from None
    if requests <= 0:
        raise ConfigError(f"the limit must be positive, got {requests}")
    return Limit(requests, PER_SECONDS[unit.strip()])


def load_limits(path: Path) -> dict[str, Limit]:
    parser = configparser.ConfigParser()
    with open(path, encoding="utf-8") as f:
        parser.read_file(f)
    if not parser.has_section("limits"):
        raise ConfigError("missing [limits] section")
    limits = {name: parse_limit(value) for name, value in parser.items("limits")}
    if "default" not in limits:
        raise ConfigError("missing a default limit")
    return limits
