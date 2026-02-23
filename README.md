# CacheForge

An async-first, multi-strategy caching library for Python. Pure stdlib — zero external dependencies.

CacheForge provides a flexible, production-ready caching layer with pluggable eviction strategies, serialization backends, and built-in statistics tracking. Designed for modern async Python applications.

## Features

- **Async-first API** — Built on `asyncio` with full `async/await` support
- **Multiple eviction strategies** — LRU, LFU, TTL, and FIFO out of the box
- **Pluggable serialization** — JSON, Pickle, or passthrough (no-op)
- **Cache-aside pattern** — `get_or_set()` for transparent cache population
- **Function caching decorator** — `@cached()` with custom key generation
- **Cache invalidation decorator** — `@cache_invalidate()` for targeted eviction
- **Built-in statistics** — Hit rate, miss count, eviction tracking
- **Thread-safe** — Safe for use in concurrent async contexts
- **Zero dependencies** — Pure Python stdlib, nothing to install

## Installation

```bash
pip install cacheforge
```

Or install from source:

```bash
git clone https://github.com/henryoyedeji/cacheforge.git
cd cacheforge
pip install -e ".[dev]"
```

## Quick Start

```python
import asyncio
from cacheforge import Cache

async def main():
    # Create a cache with LRU eviction, 100-item limit, 60s TTL
    cache = Cache(maxsize=100, ttl=60.0, strategy="lru")

    # Basic get/set
    await cache.set("user:1", {"name": "Alice", "role": "admin"})
    user = await cache.get("user:1")
    print(user)  # {"name": "Alice", "role": "admin"}

    # Cache-aside pattern
    async def fetch_user(user_id: int) -> dict:
        # Simulate DB lookup
        return {"id": user_id, "name": "Bob"}

    user = await cache.get_or_set("user:2", lambda: fetch_user(2))
    print(user)  # {"id": 2, "name": "Bob"}

    # Statistics
    stats = cache.stats()
    print(f"Hit rate: {stats.hit_rate:.1%}")

asyncio.run(main())
```

## Eviction Strategies

```python
from cacheforge import Cache

# Least Recently Used — evicts the item not accessed for the longest time
lru_cache = Cache(maxsize=100, strategy="lru")

# Least Frequently Used — evicts the item accessed the fewest times
lfu_cache = Cache(maxsize=100, strategy="lfu")

# First In First Out — evicts the oldest inserted item
fifo_cache = Cache(maxsize=100, strategy="fifo")

# TTL-only — items expire after a time-to-live, no size-based eviction
ttl_cache = Cache(ttl=300.0, strategy="ttl")
```

## Function Caching Decorator

```python
from cacheforge import Cache, cached

cache = Cache(maxsize=50, ttl=120.0)

@cached(cache, ttl=30.0)
async def get_weather(city: str) -> dict:
    # Expensive API call
    return {"city": city, "temp": 22.5}

# First call hits the function, subsequent calls return cached result
result = await get_weather("London")
```

## Custom Key Functions

```python
@cached(cache, key_fn=lambda city, units="metric": f"weather:{city}:{units}")
async def get_weather(city: str, units: str = "metric") -> dict:
    ...
```

## Serializers

```python
from cacheforge import Cache
from cacheforge.serializers import JsonSerializer, PickleSerializer, PassthroughSerializer

# JSON serialization (default) — human-readable, interoperable
json_cache = Cache(maxsize=100, serializer=JsonSerializer())

# Pickle serialization — supports arbitrary Python objects
pickle_cache = Cache(maxsize=100, serializer=PickleSerializer())

# No serialization — store objects as-is (fastest, in-process only)
raw_cache = Cache(maxsize=100, serializer=PassthroughSerializer())
```

## Cache Statistics

```python
cache = Cache(maxsize=100)
await cache.set("a", 1)
await cache.get("a")  # hit
await cache.get("b")  # miss

stats = cache.stats()
print(stats)
# CacheStats(hits=1, misses=1, evictions=0, hit_rate=0.5, size=1, max_size=100)
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest -v

# Lint
ruff check .
```

## License

MIT
