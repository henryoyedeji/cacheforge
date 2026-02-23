"""Tests for eviction strategies."""

from __future__ import annotations

import asyncio
import time

import pytest

from cacheforge.strategies import (
    FIFOStrategy,
    LFUStrategy,
    LRUStrategy,
    TTLStrategy,
    create_strategy,
)


# ---------------------------------------------------------------------------
# LRU Strategy
# ---------------------------------------------------------------------------


class TestLRUStrategy:
    def test_evicts_least_recently_used(self) -> None:
        s = LRUStrategy()
        s.on_insert("a")
        s.on_insert("b")
        s.on_insert("c")
        # Access "a" so it becomes recently used
        s.on_access("a")
        # "b" should be evicted (least recently used)
        assert s.evict() == "b"

    def test_evict_order_without_access(self) -> None:
        s = LRUStrategy()
        s.on_insert("x")
        s.on_insert("y")
        s.on_insert("z")
        assert s.evict() == "x"
        assert s.evict() == "y"
        assert s.evict() == "z"

    def test_expired_keys_evicted_first(self) -> None:
        s = LRUStrategy()
        s.on_insert("fresh", ttl=10.0)
        s.on_insert("stale", ttl=0.01)
        time.sleep(0.05)
        # Stale key should be evicted even though fresh was inserted first
        assert s.evict() == "stale"

    def test_is_expired(self) -> None:
        s = LRUStrategy()
        s.on_insert("k", ttl=0.01)
        assert s.is_expired("k") is False
        time.sleep(0.05)
        assert s.is_expired("k") is True


# ---------------------------------------------------------------------------
# LFU Strategy
# ---------------------------------------------------------------------------


class TestLFUStrategy:
    def test_evicts_least_frequently_used(self) -> None:
        s = LFUStrategy()
        s.on_insert("a")
        s.on_insert("b")
        # Access "a" several times
        s.on_access("a")
        s.on_access("a")
        s.on_access("a")
        # "b" has lowest frequency, should be evicted
        assert s.evict() == "b"

    def test_tie_broken_by_insertion_time(self) -> None:
        s = LFUStrategy()
        s.on_insert("first")
        time.sleep(0.001)  # ensure distinct insert times
        s.on_insert("second")
        # Both have frequency=1, "first" inserted earlier → evicted
        assert s.evict() == "first"

    def test_frequency_increments_on_access(self) -> None:
        s = LFUStrategy()
        s.on_insert("k")
        s.on_access("k")
        s.on_access("k")
        # Frequency should be 1 (insert) + 2 (access) = 3
        assert s._entries["k"].frequency == 3


# ---------------------------------------------------------------------------
# FIFO Strategy
# ---------------------------------------------------------------------------


class TestFIFOStrategy:
    def test_evicts_in_insertion_order(self) -> None:
        s = FIFOStrategy()
        s.on_insert("a")
        s.on_insert("b")
        s.on_insert("c")
        # Access does NOT change eviction order
        s.on_access("a")
        assert s.evict() == "a"
        assert s.evict() == "b"

    def test_delete_removes_from_queue(self) -> None:
        s = FIFOStrategy()
        s.on_insert("a")
        s.on_insert("b")
        s.on_insert("c")
        s.on_delete("a")
        assert s.evict() == "b"

    def test_clear_resets_state(self) -> None:
        s = FIFOStrategy()
        s.on_insert("a")
        s.on_insert("b")
        s.clear()
        assert s.keys() == []
        assert s.evict() is None


# ---------------------------------------------------------------------------
# TTL Strategy
# ---------------------------------------------------------------------------


class TestTTLStrategy:
    def test_expired_key_detected(self) -> None:
        s = TTLStrategy(default_ttl=0.01)
        s.on_insert("k")
        time.sleep(0.05)
        assert s.is_expired("k") is True

    def test_non_expired_key(self) -> None:
        s = TTLStrategy(default_ttl=10.0)
        s.on_insert("k")
        assert s.is_expired("k") is False

    def test_evict_returns_expired_key(self) -> None:
        s = TTLStrategy(default_ttl=0.01)
        s.on_insert("a")
        s.on_insert("b")
        time.sleep(0.05)
        evicted = s.evict()
        assert evicted in ("a", "b")


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------


class TestCreateStrategy:
    def test_create_known_strategies(self) -> None:
        for name in ("lru", "lfu", "fifo", "ttl"):
            strategy = create_strategy(name)
            assert strategy is not None

    def test_create_unknown_strategy_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown strategy"):
            create_strategy("random")
