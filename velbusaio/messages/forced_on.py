"""Forced On message classes."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ChannelsField
from velbusaio.messages.override_command import TimedOverrideCommandMessage

COMMAND_CODE = 0x14


@register(COMMAND_CODE)
class ForcedOn(TimedOverrideCommandMessage):
    """Forced On message."""

    _command_code = COMMAND_CODE
    _override = "forced_on"


@register(COMMAND_CODE)
class ForcedOnBitmask(ForcedOn):
    """Forced On message for modules that address a channel by its bit."""

    channels = ChannelsField(0)
