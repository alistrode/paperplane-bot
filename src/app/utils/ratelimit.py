"""进程内令牌桶限流：按 key（用户/群）独立计数，无需 Redis。"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class _Bucket:
    tokens: float
    updated: float = field(default_factory=time.monotonic)


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, _Bucket] = {}

    def allow(self, key: str, rate: float, burst: float) -> bool:
        """rate 为每秒补充的令牌数，burst 为桶容量。"""
        now = time.monotonic()
        bucket = self._buckets.get(key)
        if bucket is None:
            self._buckets[key] = _Bucket(tokens=burst - 1, updated=now)
            self._maybe_gc(now)
            return True
        elapsed = max(now - bucket.updated, 0.0)
        bucket.tokens = min(burst, bucket.tokens + elapsed * rate)
        bucket.updated = now
        if bucket.tokens < 1:
            return False
        bucket.tokens -= 1
        return True

    def retry_after(self, key: str, rate: float, burst: float) -> float:
        bucket = self._buckets.get(key)
        if not bucket:
            return 0.0
        missing = 1 - bucket.tokens
        return max(missing / rate, 0.0) if missing > 0 else 0.0

    def reset(self, key: str | None = None) -> None:
        if key is None:
            self._buckets.clear()
        else:
            self._buckets.pop(key, None)

    def _maybe_gc(self, now: float) -> None:
        if len(self._buckets) < 5000:
            return
        stale = [k for k, b in self._buckets.items() if now - b.updated > 3600]
        for key in stale:
            self._buckets.pop(key, None)


limiter = RateLimiter()
