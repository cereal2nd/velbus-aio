"""Forced Off message classes."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ChannelsField
from velbusaio.messages.override_command import TimedOverrideCommandMessage

COMMAND_CODE = 0x12


@register(COMMAND_CODE)
class ForcedOff(TimedOverrideCommandMessage):
    """Forced Off message."""

    _command_code = COMMAND_CODE
    _override = "forced_off"


@register(COMMAND_CODE)
class ForcedOffBitmask(ForcedOff):
    """Forced Off message for modules that address a channel by its bit."""

    channels = ChannelsField(0)
