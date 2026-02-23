"""Tests for the core Cache class."""

from __future__ import annotations

import asyncio
import time

import pytest

from cacheforge import Cache
from cacheforge.serializers import JsonSerializer, PickleSerializer


# ---------------------------------------------------------------------------
# Basic get / set
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_set_basic() -> None:
    cache = Cache(maxsize=10)
    await cache.set("key", "value")
    assert await cache.get("key") == "value"


@pytest.mark.asyncio
async def test_get_missing_key_returns_none() -> None:
    cache = Cache(maxsize=10)
    assert await cache.get("nonexistent") is None


@pytest.mark.asyncio
async def test_set_overwrite() -> None:
    cache = Cache(maxsize=10)
    await cache.set("k", 1)
    await cache.set("k", 2)
    assert await cache.get("k") == 2


# ---------------------------------------------------------------------------
# TTL expiry
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ttl_expiry() -> None:
    cache = Cache(maxsize=10, ttl=0.05, strategy="lru")
    await cache.set("k", "data")
    assert await cache.get("k") == "data"
    await asyncio.sleep(0.1)
    assert await cache.get("k") is None


@pytest.mark.asyncio
async def test_per_key_ttl_overrides_default() -> None:
    cache = Cache(maxsize=10, ttl=10.0)  # long default
    await cache.set("short", "gone", ttl=0.05)
    await asyncio.sleep(0.1)
    assert await cache.get("short") is None


# ---------------------------------------------------------------------------
# get_or_set (cache-aside)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_or_set_populates_cache() -> None:
    cache = Cache(maxsize=10)
    call_count = 0

    async def factory() -> str:
        nonlocal call_count
        call_count += 1
        return "computed"

    result1 = await cache.get_or_set("x", factory)
    result2 = await cache.get_or_set("x", factory)
    assert result1 == "computed"
    assert result2 == "computed"
    assert call_count == 1  # factory only invoked once


@pytest.mark.asyncio
async def test_get_or_set_sync_factory() -> None:
    cache = Cache(maxsize=10)
    result = await cache.get_or_set("y", lambda: 42)
    assert result == 42


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stats_tracking() -> None:
    cache = Cache(maxsize=10)
    await cache.set("a", 1)
    await cache.get("a")  # hit
    await cache.get("b")  # miss

    stats = cache.stats()
    assert stats.hits == 1
    assert stats.misses == 1
    assert stats.size == 1
    assert stats.hit_rate == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# Clear
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_clear() -> None:
    cache = Cache(maxsize=10)
    for i in range(5):
        await cache.set(f"k{i}", i)
    await cache.clear()
    assert await cache.size() == 0
    assert await cache.get("k0") is None


# ---------------------------------------------------------------------------
# Maxsize eviction
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_maxsize_eviction() -> None:
    cache = Cache(maxsize=3, strategy="lru")
    await cache.set("a", 1)
    await cache.set("b", 2)
    await cache.set("c", 3)
    await cache.set("d", 4)  # should evict "a"

    assert await cache.get("a") is None
    assert await cache.get("d") == 4
    assert await cache.size() == 3

    stats = cache.stats()
    assert stats.evictions >= 1


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_existing_key() -> None:
    cache = Cache(maxsize=10)
    await cache.set("k", "v")
    deleted = await cache.delete("k")
    assert deleted is True
    assert await cache.get("k") is None


@pytest.mark.asyncio
async def test_delete_nonexistent_key() -> None:
    cache = Cache(maxsize=10)
    deleted = await cache.delete("nope")
    assert deleted is False


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_json_serializer() -> None:
    cache = Cache(maxsize=10, serializer=JsonSerializer())
    data = {"name": "Alice", "scores": [10, 20]}
    await cache.set("user", data)
    assert await cache.get("user") == data


@pytest.mark.asyncio
async def test_pickle_serializer() -> None:
    cache = Cache(maxsize=10, serializer=PickleSerializer())
    data = {"key": frozenset([1, 2, 3])}
    await cache.set("d", data)
    assert await cache.get("d") == data


# ---------------------------------------------------------------------------
# has()
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_has_key() -> None:
    cache = Cache(maxsize=10)
    await cache.set("present", True)
    assert await cache.has("present") is True
    assert await cache.has("absent") is False
