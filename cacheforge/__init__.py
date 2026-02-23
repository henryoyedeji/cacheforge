"""CacheForge — An async-first, multi-strategy caching library."""

__version__ = "0.1.0"

from cacheforge.cache import Cache
from cacheforge.decorators import cache_invalidate, cached
from cacheforge.serializers import JsonSerializer, PassthroughSerializer, PickleSerializer
from cacheforge.stats import CacheStats, StatsTracker
from cacheforge.strategies import (
    EvictionStrategy,
    FIFOStrategy,
    LFUStrategy,
    LRUStrategy,
    TTLStrategy,
)

__all__ = [
    "Cache",
    "CacheStats",
    "EvictionStrategy",
    "FIFOStrategy",
    "JsonSerializer",
    "LFUStrategy",
    "LRUStrategy",
    "PassthroughSerializer",
    "PickleSerializer",
    "StatsTracker",
    "TTLStrategy",
    "cache_invalidate",
    "cached",
]
