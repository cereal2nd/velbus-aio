"""Set color message for VMB4LEDPWM-20 RGB(W) channels."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ByteField, DeclarativeMessage

COMMAND_CODE = 0x1E


@register(COMMAND_CODE)
class SetColorMessage(DeclarativeMessage):
    """Set RGB(W) color on a LED PWM module."""

    _command_code = COMMAND_CODE
    _priority = "high"
    _data_length = 7

    color_channel = ByteField(0)
    color_brightness = ByteField(1)
    red = ByteField(2)
    green = ByteField(3)
    blue = ByteField(4)
    white = ByteField(5)
