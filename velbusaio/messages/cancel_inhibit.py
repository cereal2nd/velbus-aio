"""Cancel Inhibit message classes."""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ChannelsField
from velbusaio.messages.override_command import OverrideCommandMessage

COMMAND_CODE = 0x17


@register(COMMAND_CODE)
class CancelInhibit(OverrideCommandMessage):
    """Cancel Inhibit message."""

    _command_code = COMMAND_CODE
    _override = "inhibit"


@register(COMMAND_CODE)
class CancelInhibitBitmask(CancelInhibit):
    """Cancel Inhibit message for modules that address a channel by its bit."""

    channels = ChannelsField(0)
