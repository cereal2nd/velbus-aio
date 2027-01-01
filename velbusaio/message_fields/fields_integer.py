"""Multi-byte integer field descriptors."""

from __future__ import annotations

from typing import Any

from velbusaio.message_fields.field import Field


class Int16Field(Field):
    """16-bit integer field (big-endian)."""

    def __init__(
        self,
        byte_index: int,
        default: int | None = 0,
        *,
        signed: bool = False,
        **kwargs: Any,
    ) -> None:
        """Initialize 16-bit field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)
        self.signed = signed

    def parse(self, data: bytes) -> int:
        """Parse 16-bit value from two bytes."""
        assert self.byte_index is not None
        value = (data[self.byte_index] << 8) | data[self.byte_index + 1]
        if self.signed and value & 0x8000:
            value -= 0x10000
        return value

    def serialize(self, value: int) -> bytes:
        """Serialize to two bytes (big-endian)."""
        if value < 0:
            value += 0x10000
        return bytes([value >> 8, value & 0xFF])


class Int24Field(Field):
    """24-bit integer field (big-endian, 3 bytes)."""

    def __init__(self, byte_index: int, default: int = 0, **kwargs: Any) -> None:
        """Initialize 24-bit field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> int:
        """Parse 24-bit value from three bytes."""
        assert self.byte_index is not None
        return (
            (data[self.byte_index] << 16)
            | (data[self.byte_index + 1] << 8)
            | data[self.byte_index + 2]
        )

    def serialize(self, value: int) -> bytes:
        """Serialize to three bytes (big-endian)."""
        return bytes([value >> 16, (value >> 8) & 0xFF, value & 0xFF])


class Int32Field(Field):
    """32-bit integer field (big-endian, 4 bytes)."""

    def __init__(self, byte_index: int, default: int = 0, **kwargs: Any) -> None:
        """Initialize 32-bit field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> int:
        """Parse 32-bit value from four bytes."""
        assert self.byte_index is not None
        return (
            (data[self.byte_index] << 24)
            | (data[self.byte_index + 1] << 16)
            | (data[self.byte_index + 2] << 8)
            | data[self.byte_index + 3]
        )

    def serialize(self, value: int) -> bytes:
        """Serialize to four bytes (big-endian)."""
        return bytes(
            [
                (value >> 24) & 0xFF,
                (value >> 16) & 0xFF,
                (value >> 8) & 0xFF,
                value & 0xFF,
            ]
        )
