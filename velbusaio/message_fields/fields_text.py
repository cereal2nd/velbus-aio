"""Temperature and string field descriptors."""

from __future__ import annotations

from typing import Any

from velbusaio.message_fields.field import Field


class TemperatureField(Field):
    """Two-byte temperature with 0.0625°C resolution (two's complement).

    The value is in the upper 11 bits. The protocol does not define the lower
    5 bits, and some modules send ones there for negative values, so drop them.
    """

    def __init__(self, byte_index: int, default: float = 0.0, **kwargs: Any) -> None:
        """Initialize temperature field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> float:
        """Parse temperature from two bytes."""
        assert self.byte_index is not None
        raw = int.from_bytes(
            data[self.byte_index : self.byte_index + 2], "big", signed=True
        )
        return (raw >> 5) * 0.0625

    def serialize(self, value: float) -> bytes:
        """Serialize temperature to two bytes."""
        return (round(value / 0.0625) << 5).to_bytes(2, "big", signed=True)


class HalfDegreeField(Field):
    """One-byte temperature with 0.5°C resolution (two's complement when signed)."""

    def __init__(
        self,
        byte_index: int,
        default: float = 0.0,
        *,
        signed: bool = True,
        **kwargs: Any,
    ) -> None:
        """Initialize half-degree temperature field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)
        self.signed = signed

    def parse(self, data: bytes) -> float:
        """Parse a half-degree temperature byte."""
        assert self.byte_index is not None
        if self.byte_index >= len(data):
            return float(self.default)
        raw = data[self.byte_index]
        if self.signed and raw & 0x80:
            raw -= 0x100
        return raw / 2

    def serialize(self, value: float) -> bytes:
        """Serialize a half-degree temperature byte."""
        return bytes([int(round(value * 2)) & 0xFF])


class StringField(Field):
    """String field for text data."""

    def __init__(
        self,
        start_index: int,
        length: int | None = None,
        default: str = "",
        **kwargs: Any,
    ) -> None:
        """Initialize string field."""
        super().__init__(byte_index=start_index, default=default, **kwargs)
        self.length = length

    def parse(self, data: bytes) -> str:
        """Parse string from bytes."""
        assert self.byte_index is not None
        if self.length is not None:
            end_index = self.byte_index + self.length
            string_bytes = data[self.byte_index : end_index]
        else:
            string_bytes = data[self.byte_index :]
        return "".join(chr(x) for x in string_bytes if x not in (0, 0xFF))

    def serialize(self, value: str) -> bytes:
        """Serialize string to bytes."""
        encoded = value.encode("ascii", "ignore")
        if self.length is None:
            return encoded
        padded = encoded[: self.length]
        return padded + bytes(self.length - len(padded))
