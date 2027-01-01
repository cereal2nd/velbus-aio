"""Channel and blind-module field descriptors."""

from __future__ import annotations

from typing import Any

from velbusaio.message_fields.field import Field


class ChannelsField(Field):
    """Field for channel bitmask parsing."""

    def __init__(
        self, byte_index: int, default: list[int] | None = None, **kwargs: Any
    ) -> None:
        """Initialize channels field."""
        super().__init__(byte_index=byte_index, default=default or [], **kwargs)

    def parse(self, data: bytes) -> list[int]:
        """Parse channels from bitmask byte."""
        assert self.byte_index is not None
        byte_value = data[self.byte_index]
        return [offset + 1 for offset in range(8) if byte_value & (1 << offset)]

    def serialize(self, channels: list[int]) -> bytes:
        """Serialize channels to bitmask byte."""
        result = 0
        for offset in range(8):
            if offset + 1 in channels:
                result += 1 << offset
        return bytes([result])


class ChannelField(Field):
    """Field for single channel parsing from a bitmask byte."""

    def __init__(self, byte_index: int, default: int = 0, **kwargs: Any) -> None:
        """Initialize channel field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> int:
        """Parse single channel from bitmask byte."""
        assert self.byte_index is not None
        byte_value = data[self.byte_index]
        channels = [offset + 1 for offset in range(8) if byte_value & (1 << offset)]
        if len(channels) != 1:
            raise ValueError(f"Expected exactly one channel, got {len(channels)}")
        return channels[0]

    def serialize(self, channel: int) -> bytes:
        """Serialize single channel to bitmask byte."""
        if channel <= 0:
            return bytes([0x00])
        return bytes([1 << (channel - 1)])


class ChannelIndexField(Field):
    """Channel index byte (1-8), stored as list[int] for API consistency."""

    def __init__(
        self, byte_index: int, default: list[int] | None = None, **kwargs: Any
    ) -> None:
        """Initialize channel index field."""
        super().__init__(byte_index=byte_index, default=default or [], **kwargs)

    def parse(self, data: bytes) -> list[int]:
        """Parse channel index byte to list of one channel (or empty)."""
        assert self.byte_index is not None
        value = data[self.byte_index]
        return [value] if value else []

    def serialize(self, channels: list[int]) -> bytes:
        """Serialize first channel to index byte (1-8), or 0 if empty."""
        return bytes([channels[0] if channels else 0])


class BlindChannelField(Field):
    """Channel field for VMB1BL/VMB2BL blind modules."""

    def __init__(self, byte_index: int, default: int = 0, **kwargs: Any) -> None:
        """Initialize blind channel field."""
        super().__init__(byte_index=byte_index, default=default, **kwargs)

    def parse(self, data: bytes) -> int:
        """Parse channel from VMB1BL/VMB2BL encoding."""
        assert self.byte_index is not None
        tmp = (data[self.byte_index] >> 1) & 0x03
        return 1 if tmp == 1 else 2

    def serialize(self, channel: int) -> bytes:
        """Serialize channel to VMB1BL/VMB2BL byte."""
        return bytes([0x03 if channel == 1 else 0x0C])


class BlindStatusField(Field):
    """Status field for VMB1BL/VMB2BL blind status."""

    def __init__(
        self,
        byte_index: int,
        channel_byte_index: int = 0,
        default: int = 0,
        **kwargs: Any,
    ) -> None:
        """Initialize blind status field."""
        super().__init__(
            byte_index=byte_index, default=default, serializable=False, **kwargs
        )
        self.channel_byte_index = channel_byte_index

    def parse(self, data: bytes) -> int:
        """Parse 2-bit status for this channel from status byte."""
        assert self.byte_index is not None
        tmp = (data[self.channel_byte_index] >> 1) & 0x03
        channel = 1 if tmp == 1 else 2
        return (data[self.byte_index] >> ((channel - 1) * 2)) & 0x03

    def serialize(self, value: int) -> bytes:
        """Serialize placeholder for receive-only messages."""
        return bytes([value])
