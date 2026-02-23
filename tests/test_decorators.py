"""Tests for caching decorators."""

from __future__ import annotations

import asyncio

import pytest

from cacheforge import Cache
from cacheforge.decorators import cache_invalidate, cached


# ---------------------------------------------------------------------------
# @cached decorator
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cached_decorator_caches_result() -> None:
    cache = Cache(maxsize=10)
    call_count = 0

    @cached(cache)
    async def compute(x: int) -> int:
        nonlocal call_count
        call_count += 1
        return x * 2

    assert await compute(5) == 10
    assert await compute(5) == 10
    assert call_count == 1


@pytest.mark.asyncio
async def test_cached_decorator_with_custom_key_fn() -> None:
    cache = Cache(maxsize=10)
    call_count = 0

    @cached(cache, key_fn=lambda n: f"fib:{n}")
    async def fib(n: int) -> int:
        nonlocal call_count
        call_count += 1
        if n <= 1:
            return n
        return n  # simplified for test

    await fib(10)
    await fib(10)
    assert call_count == 1


@pytest.mark.asyncio
async def test_cached_decorator_with_ttl() -> None:
    cache = Cache(maxsize=10)

    @cached(cache, ttl=0.05)
    async def fetch() -> str:
        return "data"

    result1 = await fetch()
    assert result1 == "data"
    await asyncio.sleep(0.1)
    # After TTL expires, function should be called again
    result2 = await fetch()
    assert result2 == "data"


@pytest.mark.asyncio
async def test_cached_decorator_different_args() -> None:
    cache = Cache(maxsize=10)

    @cached(cache)
    async def square(x: int) -> int:
        return x ** 2

    assert await square(3) == 9
    assert await square(4) == 16
    stats = cache.stats()
    assert stats.misses == 2  # each unique argument is a miss


# ---------------------------------------------------------------------------
# @cache_invalidate decorator
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cache_invalidate_decorator() -> None:
    cache = Cache(maxsize=10)
    await cache.set("user:1", {"name": "Alice"})

    @cache_invalidate(cache, key_fn=lambda user_id, **kw: f"user:{user_id}")
    async def update_user(user_id: int, name: str) -> None:
        pass  # write to DB etc.

    assert await cache.get("user:1") == {"name": "Alice"}
    await update_user(1, name="Bob")
    # Cache entry should be invalidated
    assert await cache.get("user:1") is None


@pytest.mark.asyncio
async def test_cache_invalidate_returns_function_result() -> None:
    cache = Cache(maxsize=10)

    @cache_invalidate(cache, key_fn=lambda: "k")
    async def do_work() -> str:
        return "done"

    result = await do_work()
    assert result == "done"
