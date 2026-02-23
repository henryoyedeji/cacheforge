"""Serialization backends for cache values."""

from __future__ import annotations

import json
import pickle
from abc import ABC, abstractmethod
from typing import Any


class Serializer(ABC):
    """Abstract base class for cache value serializers."""

    @abstractmethod
    def serialize(self, value: Any) -> Any:
        """Serialize a value for storage."""

    @abstractmethod
    def deserialize(self, data: Any) -> Any:
        """Deserialize a stored value back to its original form."""


class JsonSerializer(Serializer):
    """JSON-based serializer.

    Stores values as JSON strings. Suitable for JSON-compatible types
    (dicts, lists, strings, numbers, booleans, None).
    """

    def serialize(self, value: Any) -> str:
        return json.dumps(value)

    def deserialize(self, data: Any) -> Any:
        if isinstance(data, str):
            return json.loads(data)
        return data


class PickleSerializer(Serializer):
    """Pickle-based serializer.

    Stores values as pickle byte strings. Supports arbitrary Python objects
    but is not safe for untrusted data.
    """

    def __init__(self, protocol: int | None = None) -> None:
        self._protocol = protocol

    def serialize(self, value: Any) -> bytes:
        return pickle.dumps(value, protocol=self._protocol)

    def deserialize(self, data: Any) -> Any:
        if isinstance(data, bytes):
            return pickle.loads(data)  # noqa: S301
        return data


class PassthroughSerializer(Serializer):
    """No-op serializer — stores values as-is.

    The fastest option for in-process caching where serialization
    overhead is unnecessary.
    """

    def serialize(self, value: Any) -> Any:
        return value

    def deserialize(self, data: Any) -> Any:
        return data
