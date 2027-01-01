"""Base field descriptor for declarative Velbus messages."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class Field:
    """Base field descriptor for message attributes."""

    serializable: bool = True

    def __init__(
        self,
        byte_index: int | None = None,
        default: Any = None,
        parser: Callable[[bytes], Any] | None = None,
        serializer: Callable[[Any], bytes] | None = None,
        *,
        serializable: bool | None = None,
        json_map: dict[Any, Any] | None = None,
    ) -> None:
        """Initialize field descriptor."""
        self.byte_index = byte_index
        self.default = default
        self.parser = parser
        self.serializer = serializer
        self.json_map = json_map
        if serializable is not None:
            self.serializable = serializable
        self.name: str | None = None

    def __set_name__(self, owner: type, name: str) -> None:
        """Store the field name."""
        self.name = name

    def __get__(self, obj: Any, objtype: type | None = None) -> Any:
        """Get the field value."""
        if obj is None:
            return self
        if self.name is None:
            raise AttributeError("Field name is not set")
        return obj.__dict__.get(self.name, self.default)

    def __set__(self, obj: Any, value: Any) -> None:
        """Set the field value."""
        if self.name is None:
            raise AttributeError("Field name is not set")
        obj.__dict__[self.name] = value

    def parse(self, data: bytes) -> Any:
        """Parse value from data bytes."""
        if self.parser is not None:
            return self.parser(data)
        if self.byte_index is not None:
            return data[self.byte_index]
        return self.default

    def serialize(self, value: Any) -> bytes:
        """Serialize value to bytes."""
        if self.serializer is not None:
            return self.serializer(value)
        if isinstance(value, int):
            return bytes([value])
        return b""

    def to_json_value(self, value: Any) -> Any:
        """Convert a parsed value for JSON output."""
        if self.json_map is not None:
            return self.json_map.get(value, value)
        return value
