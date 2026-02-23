"""Decorator utilities for function-level caching."""

from __future__ import annotations

import asyncio
import functools
from typing import Any, Callable, Awaitable

from cacheforge.cache import Cache


def cached(
    cache: Cache,
    ttl: float | None = None,
    key_fn: Callable[..., str] | None = None,
) -> Callable:
    """Decorator that caches the return value of an async function.

    Parameters
    ----------
    cache:
        The ``Cache`` instance to use for storage.
    ttl:
        Optional per-entry TTL override in seconds.
    key_fn:
        Optional callable that receives the same ``*args, **kwargs`` as the
        decorated function and returns the cache key string.  When omitted,
        a key is derived automatically from the function's qualified name
        and its arguments.

    Example
    -------
    >>> cache = Cache(maxsize=100)
    >>> @cached(cache, ttl=60)
    ... async def fetch_user(user_id: int) -> dict:
    ...     ...
    """

    def decorator(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            if key_fn is not None:
                key = key_fn(*args, **kwargs)
            else:
                key = _build_key(fn, args, kwargs)

            value = await cache.get(key)
            if value is not None:
                return value

            result = await fn(*args, **kwargs)
            await cache.set(key, result, ttl=ttl)
            return result

        # Expose the cache on the wrapper for programmatic invalidation
        wrapper.cache = cache  # type: ignore[attr-defined]
        return wrapper

    return decorator


def cache_invalidate(
    cache: Cache,
    key_fn: Callable[..., str] | None = None,
) -> Callable:
    """Decorator that invalidates a cache entry after the function executes.

    Useful for write-through patterns where a mutation should clear stale
    cached data.

    Parameters
    ----------
    cache:
        The ``Cache`` instance to invalidate against.
    key_fn:
        Callable that receives the same ``*args, **kwargs`` as the decorated
        function and returns the cache key to delete.  Required.

    Example
    -------
    >>> @cache_invalidate(cache, key_fn=lambda user_id, **kw: f"user:{user_id}")
    ... async def update_user(user_id: int, data: dict) -> None:
    ...     ...
    """

    def decorator(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = await fn(*args, **kwargs)
            if key_fn is not None:
                key = key_fn(*args, **kwargs)
                await cache.delete(key)
            return result

        return wrapper

    return decorator


def _build_key(fn: Callable, args: tuple, kwargs: dict) -> str:
    """Build a deterministic cache key from function identity and arguments."""
    parts = [fn.__module__, fn.__qualname__]
    for arg in args:
        parts.append(repr(arg))
    for k, v in sorted(kwargs.items()):
        parts.append(f"{k}={v!r}")
    return ":".join(parts)
