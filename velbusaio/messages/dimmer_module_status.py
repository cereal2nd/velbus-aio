"""Dimmer Module Status message class (command 0xEE).

Used by the multi channel 20 series dimmers: ``VMB4LEDPWM-20``, ``VMB2DC-20``
and ``VMB8DC-20``. Every status byte holds one bit per channel (bit 0 is
channel 1). The dim levels are not part of this message, they are reported by
``COMMAND_DIMVALUE_STATUS`` (``0xA5``).
"""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ByteField, ComputedField, DeclarativeMessage
from velbusaio.messages.module_status import PROGRAM_SELECTION

COMMAND_CODE = 0xEE


@register(COMMAND_CODE)
class DimmerModuleStatusMessage(DeclarativeMessage):
    """Dimmer Module Status message."""

    _command_code = COMMAND_CODE
    _data_length = 7
    _generates_data_to_binary = False

    status_bits = ByteField(0)
    inhibited_bits = ByteField(1)
    forced_on_bits = ByteField(2)
    forced_off_bits = ByteField(3)
    program_disabled_bits = ByteField(4)
    error_bits = ByteField(5)
    alarm_bits = ByteField(6)
    selected_program_str = ComputedField(
        parser=lambda data: PROGRAM_SELECTION[data[6] & 0x03],
        default=PROGRAM_SELECTION[0],
    )

    def is_inhibited(self, channel: int) -> bool:
        """:return: bool"""
        return bool(self.inhibited_bits & (1 << (channel - 1)))

    def is_forced_on(self, channel: int) -> bool:
        """:return: bool"""
        return bool(self.forced_on_bits & (1 << (channel - 1)))

    def is_forced_off(self, channel: int) -> bool:
        """:return: bool"""
        return bool(self.forced_off_bits & (1 << (channel - 1)))

    def is_program_disabled(self, channel: int) -> bool:
        """:return: bool"""
        return bool(self.program_disabled_bits & (1 << (channel - 1)))
