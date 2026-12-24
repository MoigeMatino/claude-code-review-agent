from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import Callable

from .bucket import TokenBucket
from .config import Limit


class RateLimiter:
    """One token bucket per (client, route group). Keeps at most `max_clients` buckets,
    dropping the least recently used, so memory stays bounded under many clients."""

    def __init__(
        self,
        limits: dict[str, Limit],
        max_clients: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if "default" not in limits:
            raise ValueError("limits need a default")
        if max_clients <= 0:
            raise ValueError("max_clients must be positive")
        self.limits = limits
        self.max_clients = max_clients
        self._clock = clock
        self._buckets: OrderedDict[tuple[str, str], TokenBucket] = OrderedDict()
        self._lock = threading.Lock()

    def _bucket(self, client: str, group: str) -> TokenBucket:
        key = (client, group)
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                limit = self.limits.get(group, self.limits["default"])
                bucket = TokenBucket(limit.requests, limit.rate, self._clock)
                self._buckets[key] = bucket
                if len(self._buckets) > self.max_clients:
                    self._buckets.popitem(last=False)
            else:
                self._buckets.move_to_end(key)
            return bucket

    def allow(self, client: str, group: str = "default") -> bool:
        return self._bucket(client, group).try_take()

    def retry_after(self, client: str, group: str = "default") -> float:
        return self._bucket(client, group).wait_time()
