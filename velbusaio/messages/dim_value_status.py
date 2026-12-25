"""Dim Value Status (0xA5) message class.

Shared across Velbus modules that emit ``COMMAND_DIMVALUE_STATUS`` (``0xA5``):
``VMBDALI``, ``VMBDALI-20``, ``VMB4LEDPWM-20``, ``VMB2DC-20``, and ``VMB8DC-20``.

:author: Niels Laukens
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Final

from velbusaio.command_registry import register
from velbusaio.message_fields import ByteField, DeclarativeMessage, Field

COMMAND_CODE: Final = 0xA5


@register(COMMAND_CODE)
class DimValueStatus(DeclarativeMessage):
    """Dim Value Status (0xA5) message.

    Valid dim values are ``0..254``; ``0xFF`` (``255``) means unchanged.
    """

    NO_CHANGE: Final = 0xFF

    _command_code = COMMAND_CODE
    _data_length = 2

    channel = ByteField(0, default=0)
    dim_values = Field(
        default=[],
        parser=lambda data: list(data[1:]),
        serializer=bytes,
    )

    def iter_channel_values(self) -> Iterator[tuple[int, int]]:
        """Yield ``(channel, dim_value)`` pairs, skipping ``NO_CHANGE`` (``0xFF``)."""
        first_ch = int(self.channel)
        for offset, dim_value in enumerate(self.dim_values):
            if dim_value != self.NO_CHANGE:
                yield first_ch + offset, dim_value
