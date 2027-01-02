"""Shared base of the forced on, forced off and inhibit messages and their cancels."""

from __future__ import annotations

from velbusaio.message_fields import ChannelIndexField, DeclarativeMessage, Int24Field

ALL_CHANNELS = 0xFF
PERMANENT = 0xFFFFFF


class OverrideCommandMessage(DeclarativeMessage):
    """Override what an output does, or cancel that.

    The channel is sent as a number. Older modules expect the bit of the channel
    instead: their specs must use the ``...Bitmask`` variants.
    """

    _priority = "high"

    channels = ChannelIndexField(0)

    @property
    def command_code(self) -> int:
        """Return the command byte."""
        return self._command_code

    @property
    def channel(self) -> int:
        """Return the first channel, or 0 when there is none."""
        return int(self.channels[0]) if self.channels else 0

    @channel.setter
    def channel(self, channel: int) -> None:
        """Address a single channel."""
        self.channels = [channel]

    def addresses(self, channel: int) -> bool:
        """Return whether the command is meant for this channel."""
        return channel in self.channels or ALL_CHANNELS in self.channels

    def is_permanent(self) -> bool:
        """Return whether the override lasts until it is cancelled."""
        return False


class TimedOverrideCommandMessage(OverrideCommandMessage):
    """Start an override that ends after ``delay_time`` seconds."""

    delay_time = Int24Field(1)

    def is_permanent(self) -> bool:
        """Return whether the override lasts until it is cancelled."""
        return bool(self.delay_time == PERMANENT)
