"""Core cache implementation."""

from __future__ import annotations

import asyncio
from typing import Any, Callable, Awaitable

from cacheforge.serializers import PassthroughSerializer, Serializer
from cacheforge.stats import CacheStats, StatsTracker
from cacheforge.strategies import EvictionStrategy, create_strategy


class Cache:
    """Async-first, multi-strategy cache.

    Parameters
    ----------
    maxsize:
        Maximum number of items the cache can hold. ``None`` means unlimited.
    ttl:
        Default time-to-live in seconds for cache entries. ``None`` means
        entries do not expire unless an explicit TTL is passed to ``set()``.
    strategy:
        Eviction strategy — either a strategy name (``"lru"``, ``"lfu"``,
        ``"fifo"``, ``"ttl"``) or an ``EvictionStrategy`` instance.
    serializer:
        Serializer for cache values. Defaults to ``PassthroughSerializer``.
    """

    __slots__ = ("_maxsize", "_store", "_strategy", "_serializer", "_stats", "_lock")

    def __init__(
        self,
        maxsize: int | None = None,
        ttl: float | None = None,
        strategy: str | EvictionStrategy = "lru",
        serializer: Serializer | None = None,
    ) -> None:
        if maxsize is not None and maxsize < 1:
            raise ValueError("maxsize must be a positive integer or None")
        self._maxsize = maxsize
        self._store: dict[str, Any] = {}
        if isinstance(strategy, str):
            self._strategy = create_strategy(strategy, default_ttl=ttl)
        else:
            self._strategy = strategy
        self._serializer = serializer or PassthroughSerializer()
        self._stats = StatsTracker()
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get(self, key: str) -> Any | None:
        """Retrieve a value from the cache.

        Returns ``None`` if the key is missing or expired.
        """
        async with self._lock:
            if key not in self._store:
                self._stats.record_miss()
                return None

            if self._strategy.is_expired(key):
                self._remove(key)
                self._stats.record_miss()
                return None

            self._strategy.on_access(key)
            self._stats.record_hit()
            return self._serializer.deserialize(self._store[key])

    async def set(self, key: str, value: Any, ttl: float | None = None) -> None:
        """Store a value in the cache.

        Parameters
        ----------
        key:
            Cache key.
        value:
            Value to store.
        ttl:
            Optional per-key TTL in seconds (overrides default).
        """
        async with self._lock:
            serialized = self._serializer.serialize(value)

            # If key already exists, just update in place
            if key in self._store:
                self._store[key] = serialized
                self._strategy.on_insert(key, ttl=ttl)
                return

            # Evict if at capacity
            if self._maxsize is not None and len(self._store) >= self._maxsize:
                self._evict()

            self._store[key] = serialized
            self._strategy.on_insert(key, ttl=ttl)

    async def delete(self, key: str) -> bool:
        """Delete a key from the cache. Returns True if the key existed."""
        async with self._lock:
            if key in self._store:
                self._remove(key)
                return True
            return False

    async def clear(self) -> None:
        """Remove all entries from the cache."""
        async with self._lock:
            self._store.clear()
            self._strategy.clear()

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Any | Awaitable[Any]],
        ttl: float | None = None,
    ) -> Any:
        """Cache-aside pattern: return cached value or compute and store it.

        Parameters
        ----------
        key:
            Cache key.
        factory:
            Zero-argument callable (sync or async) that produces the value
            to cache on a miss.
        ttl:
            Optional per-key TTL override.
        """
        value = await self.get(key)
        if value is not None:
            return value

        result = factory()
        if asyncio.iscoroutine(result) or asyncio.isfuture(result):
            result = await result

        await self.set(key, result, ttl=ttl)
        return result

    def stats(self) -> CacheStats:
        """Return a snapshot of cache statistics."""
        return self._stats.snapshot(size=len(self._store), max_size=self._maxsize)

    async def size(self) -> int:
        """Return the number of items currently in the cache."""
        async with self._lock:
            return len(self._store)

    async def has(self, key: str) -> bool:
        """Check if a key exists and has not expired."""
        async with self._lock:
            if key not in self._store:
                return False
            if self._strategy.is_expired(key):
                self._remove(key)
                return False
            return True

    # ------------------------------------------------------------------
    # Internal helpers (must be called under self._lock)
    # ------------------------------------------------------------------

    def _remove(self, key: str) -> None:
        """Remove a key from the store and strategy tracker."""
        self._store.pop(key, None)
        self._strategy.on_delete(key)

    def _evict(self) -> None:
        """Evict a single entry determined by the eviction strategy."""
        victim = self._strategy.evict()
        if victim is not None:
            self._store.pop(victim, None)
            self._stats.record_eviction()
