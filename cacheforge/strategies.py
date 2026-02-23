"""Eviction strategies for cache management."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any


class EvictionStrategy(ABC):
    """Abstract base class for cache eviction strategies."""

    @abstractmethod
    def on_access(self, key: str) -> None:
        """Called when a key is accessed (get)."""

    @abstractmethod
    def on_insert(self, key: str, ttl: float | None = None) -> None:
        """Called when a key is inserted or updated (set)."""

    @abstractmethod
    def on_delete(self, key: str) -> None:
        """Called when a key is explicitly deleted."""

    @abstractmethod
    def evict(self) -> str | None:
        """Select and return the key to evict, or None if nothing to evict."""

    @abstractmethod
    def clear(self) -> None:
        """Clear all internal tracking state."""

    @abstractmethod
    def is_expired(self, key: str) -> bool:
        """Check whether a key has expired (TTL-based)."""

    @abstractmethod
    def keys(self) -> list[str]:
        """Return all tracked keys."""


class LRUStrategy(EvictionStrategy):
    """Least Recently Used eviction strategy.

    Evicts the key that has not been accessed for the longest time.
    Uses an OrderedDict, moving accessed keys to the end.
    """

    def __init__(self, default_ttl: float | None = None) -> None:
        self._order: OrderedDict[str, float | None] = OrderedDict()
        self._default_ttl = default_ttl
        self._expiry: dict[str, float] = {}

    def on_access(self, key: str) -> None:
        if key in self._order:
            self._order.move_to_end(key)

    def on_insert(self, key: str, ttl: float | None = None) -> None:
        if key in self._order:
            self._order.move_to_end(key)
        self._order[key] = True
        effective_ttl = ttl if ttl is not None else self._default_ttl
        if effective_ttl is not None:
            self._expiry[key] = time.monotonic() + effective_ttl
        elif key in self._expiry:
            del self._expiry[key]

    def on_delete(self, key: str) -> None:
        self._order.pop(key, None)
        self._expiry.pop(key, None)

    def evict(self) -> str | None:
        if not self._order:
            return None
        # Evict expired keys first
        now = time.monotonic()
        for k in list(self._order):
            if k in self._expiry and self._expiry[k] <= now:
                self._order.pop(k, None)
                self._expiry.pop(k, None)
                return k
        # Otherwise evict the least recently used (front of OrderedDict)
        key, _ = self._order.popitem(last=False)
        self._expiry.pop(key, None)
        return key

    def clear(self) -> None:
        self._order.clear()
        self._expiry.clear()

    def is_expired(self, key: str) -> bool:
        if key not in self._expiry:
            return False
        return time.monotonic() >= self._expiry[key]

    def keys(self) -> list[str]:
        return list(self._order)


class LFUStrategy(EvictionStrategy):
    """Least Frequently Used eviction strategy.

    Evicts the key that has been accessed the fewest times.
    Ties are broken by oldest insertion time.
    """

    @dataclass(slots=True)
    class _Entry:
        frequency: int = 0
        insert_time: float = 0.0
        expiry: float | None = None

    def __init__(self, default_ttl: float | None = None) -> None:
        self._entries: dict[str, LFUStrategy._Entry] = {}
        self._default_ttl = default_ttl

    def on_access(self, key: str) -> None:
        if key in self._entries:
            self._entries[key].frequency += 1

    def on_insert(self, key: str, ttl: float | None = None) -> None:
        now = time.monotonic()
        effective_ttl = ttl if ttl is not None else self._default_ttl
        expiry = now + effective_ttl if effective_ttl is not None else None
        if key in self._entries:
            self._entries[key].expiry = expiry
            self._entries[key].frequency += 1
        else:
            self._entries[key] = LFUStrategy._Entry(
                frequency=1,
                insert_time=now,
                expiry=expiry,
            )

    def on_delete(self, key: str) -> None:
        self._entries.pop(key, None)

    def evict(self) -> str | None:
        if not self._entries:
            return None
        # Evict expired keys first
        now = time.monotonic()
        for k, entry in list(self._entries.items()):
            if entry.expiry is not None and entry.expiry <= now:
                del self._entries[k]
                return k
        # Evict the least frequently used, break ties by insertion order
        victim = min(
            self._entries,
            key=lambda k: (self._entries[k].frequency, self._entries[k].insert_time),
        )
        del self._entries[victim]
        return victim

    def clear(self) -> None:
        self._entries.clear()

    def is_expired(self, key: str) -> bool:
        entry = self._entries.get(key)
        if entry is None or entry.expiry is None:
            return False
        return time.monotonic() >= entry.expiry

    def keys(self) -> list[str]:
        return list(self._entries)


class FIFOStrategy(EvictionStrategy):
    """First In First Out eviction strategy.

    Evicts the oldest inserted key regardless of access pattern.
    """

    def __init__(self, default_ttl: float | None = None) -> None:
        self._order: OrderedDict[str, float | None] = OrderedDict()
        self._default_ttl = default_ttl
        self._expiry: dict[str, float] = {}

    def on_access(self, key: str) -> None:
        # FIFO does not reorder on access
        pass

    def on_insert(self, key: str, ttl: float | None = None) -> None:
        # If key exists, keep its original position (FIFO semantics)
        if key not in self._order:
            self._order[key] = True
        effective_ttl = ttl if ttl is not None else self._default_ttl
        if effective_ttl is not None:
            self._expiry[key] = time.monotonic() + effective_ttl
        elif key in self._expiry:
            del self._expiry[key]

    def on_delete(self, key: str) -> None:
        self._order.pop(key, None)
        self._expiry.pop(key, None)

    def evict(self) -> str | None:
        if not self._order:
            return None
        now = time.monotonic()
        for k in list(self._order):
            if k in self._expiry and self._expiry[k] <= now:
                self._order.pop(k, None)
                self._expiry.pop(k, None)
                return k
        key, _ = self._order.popitem(last=False)
        self._expiry.pop(key, None)
        return key

    def clear(self) -> None:
        self._order.clear()
        self._expiry.clear()

    def is_expired(self, key: str) -> bool:
        if key not in self._expiry:
            return False
        return time.monotonic() >= self._expiry[key]

    def keys(self) -> list[str]:
        return list(self._order)


class TTLStrategy(EvictionStrategy):
    """Time-based expiry strategy.

    Items are evicted solely based on their time-to-live.
    No size-based eviction — relies entirely on expiration.
    """

    def __init__(self, default_ttl: float | None = None) -> None:
        self._expiry: dict[str, float] = {}
        self._insertion_order: OrderedDict[str, bool] = OrderedDict()
        self._default_ttl = default_ttl

    def on_access(self, key: str) -> None:
        pass

    def on_insert(self, key: str, ttl: float | None = None) -> None:
        effective_ttl = ttl if ttl is not None else self._default_ttl
        if effective_ttl is not None:
            self._expiry[key] = time.monotonic() + effective_ttl
        if key not in self._insertion_order:
            self._insertion_order[key] = True

    def on_delete(self, key: str) -> None:
        self._expiry.pop(key, None)
        self._insertion_order.pop(key, None)

    def evict(self) -> str | None:
        now = time.monotonic()
        for k in list(self._insertion_order):
            if k in self._expiry and self._expiry[k] <= now:
                self._expiry.pop(k, None)
                self._insertion_order.pop(k, None)
                return k
        # If maxsize is hit but nothing expired, evict oldest
        if self._insertion_order:
            key, _ = self._insertion_order.popitem(last=False)
            self._expiry.pop(key, None)
            return key
        return None

    def clear(self) -> None:
        self._expiry.clear()
        self._insertion_order.clear()

    def is_expired(self, key: str) -> bool:
        if key not in self._expiry:
            return False
        return time.monotonic() >= self._expiry[key]

    def keys(self) -> list[str]:
        return list(self._insertion_order)


# Registry for strategy names → classes
STRATEGY_REGISTRY: dict[str, type[EvictionStrategy]] = {
    "lru": LRUStrategy,
    "lfu": LFUStrategy,
    "fifo": FIFOStrategy,
    "ttl": TTLStrategy,
}


def create_strategy(name: str, default_ttl: float | None = None) -> EvictionStrategy:
    """Create a strategy instance by name."""
    cls = STRATEGY_REGISTRY.get(name.lower())
    if cls is None:
        valid = ", ".join(sorted(STRATEGY_REGISTRY))
        raise ValueError(f"Unknown strategy {name!r}. Valid strategies: {valid}")
    return cls(default_ttl=default_ttl)
