"""Cancel Forced On message classes."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ChannelsField
from velbusaio.messages.override_command import OverrideCommandMessage

COMMAND_CODE = 0x15


@register(COMMAND_CODE)
class CancelForcedOn(OverrideCommandMessage):
    """Cancel Forced On message."""

    _command_code = COMMAND_CODE
    _override = "forced_on"


@register(COMMAND_CODE)
class CancelForcedOnBitmask(CancelForcedOn):
    """Cancel Forced On message for modules that address a channel by its bit."""

    channels = ChannelsField(0)
