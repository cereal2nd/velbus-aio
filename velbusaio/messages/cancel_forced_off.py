"""Cancel Forced Off message classes."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ChannelsField
from velbusaio.messages.override_command import OverrideCommandMessage

COMMAND_CODE = 0x13


@register(COMMAND_CODE)
class CancelForcedOff(OverrideCommandMessage):
    """Cancel Forced Off message."""

    _command_code = COMMAND_CODE
    _override = "forced_off"


@register(COMMAND_CODE)
class CancelForcedOffBitmask(CancelForcedOff):
    """Cancel Forced Off message for modules that address a channel by its bit."""

    channels = ChannelsField(0)
