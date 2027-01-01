"""Scalar and computed field descriptors."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from velbusaio.message_fields.field import Field


class ByteField(Field):
    """Single byte field."""

    def __init__(self, byte_index: int, default: int | None = 0, **kwargs: Any) -> None:
        """Initialize byte field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> int:
        """Parse byte from data."""
        assert self.byte_index is not None
        return data[self.byte_index]

    def serialize(self, value: int) -> bytes:
        """Serialize to single byte."""
        return bytes([value])


class BitField(Field):
    """Bit or bit-mask field within a single byte."""

    def __init__(
        self,
        byte_index: int,
        mask: int,
        *,
        shift: int = 0,
        default: Any = 0,
        as_bool: bool = False,
        json_map: dict[Any, Any] | None = None,
        serializable: bool = False,
    ) -> None:
        """Initialize bit field."""
        super().__init__(
            byte_index=byte_index,
            default=default,
            json_map=json_map,
            serializable=serializable,
        )
        self.mask = mask
        self.shift = shift
        self.as_bool = as_bool

    def parse(self, data: bytes) -> Any:
        """Parse masked bits from data."""
        assert self.byte_index is not None
        value = data[self.byte_index] & self.mask
        if self.shift:
            value >>= self.shift
        if self.as_bool:
            return value != 0
        return value

    def serialize(self, value: Any) -> bytes:
        """Serialize bit field (rarely used on transmit messages)."""
        if self.as_bool:
            bit_value = self.mask if value else 0
        else:
            bit_value = (int(value) << self.shift) & self.mask
        return bytes([bit_value])


class MappedField(Field):
    """Field whose JSON representation uses a lookup map."""

    def __init__(
        self,
        byte_index: int | None = None,
        *,
        default: Any = None,
        parser: Callable[[bytes], Any] | None = None,
        serializer: Callable[[Any], bytes] | None = None,
        json_map: dict[Any, Any] | None = None,
        serializable: bool = True,
    ) -> None:
        """Initialize mapped field."""
        super().__init__(
            byte_index=byte_index,
            default=default,
            parser=parser,
            serializer=serializer,
            json_map=json_map,
            serializable=serializable,
        )


class ComputedField(Field):
    """Derived field populated from data but not tied to a fixed byte index."""

    def __init__(
        self,
        parser: Callable[[bytes], Any],
        *,
        default: Any = None,
        serializer: Callable[[Any], bytes] | None = None,
        serializable: bool = False,
        json_map: dict[Any, Any] | None = None,
    ) -> None:
        """Initialize computed field."""
        super().__init__(
            byte_index=None,
            default=default,
            parser=parser,
            serializer=serializer,
            serializable=serializable,
            json_map=json_map,
        )


class RawTailField(Field):
    """Remaining bytes from a start index."""

    def __init__(self, start_index: int, default: bytes = b"") -> None:
        """Initialize raw tail field."""
        start = start_index

        def parse_tail(data: bytes) -> bytes:
            return data[start:]

        super().__init__(
            byte_index=start_index,
            default=default,
            parser=parse_tail,
            serializer=bytes,
            serializable=True,
        )
        self.start_index = start_index

    def parse(self, data: bytes) -> bytes:
        """Parse remaining bytes."""
        return data[self.start_index :]
