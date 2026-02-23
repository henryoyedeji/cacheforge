"""Cache statistics tracking."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CacheStats:
    """Immutable snapshot of cache statistics."""

    hits: int = 0
    misses: int = 0
    evictions: int = 0
    hit_rate: float = 0.0
    size: int = 0
    max_size: int | None = None

    def __str__(self) -> str:
        return (
            f"CacheStats(hits={self.hits}, misses={self.misses}, "
            f"evictions={self.evictions}, hit_rate={self.hit_rate:.4f}, "
            f"size={self.size}, max_size={self.max_size})"
        )


class StatsTracker:
    """Thread-safe cache statistics collector."""

    __slots__ = ("_hits", "_misses", "_evictions", "_lock")

    def __init__(self) -> None:
        self._hits: int = 0
        self._misses: int = 0
        self._evictions: int = 0
        self._lock = threading.Lock()

    def record_hit(self) -> None:
        """Record a cache hit."""
        with self._lock:
            self._hits += 1

    def record_miss(self) -> None:
        """Record a cache miss."""
        with self._lock:
            self._misses += 1

    def record_eviction(self, count: int = 1) -> None:
        """Record one or more cache evictions."""
        with self._lock:
            self._evictions += count

    def snapshot(self, *, size: int = 0, max_size: int | None = None) -> CacheStats:
        """Return an immutable snapshot of the current statistics."""
        with self._lock:
            total = self._hits + self._misses
            hit_rate = self._hits / total if total > 0 else 0.0
            return CacheStats(
                hits=self._hits,
                misses=self._misses,
                evictions=self._evictions,
                hit_rate=hit_rate,
                size=size,
                max_size=max_size,
            )

    def reset(self) -> None:
        """Reset all counters to zero."""
        with self._lock:
            self._hits = 0
            self._misses = 0
            self._evictions = 0
