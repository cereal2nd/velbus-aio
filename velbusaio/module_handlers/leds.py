"""Channel LED state handlers."""

from __future__ import annotations

from velbusaio.messages.clear_led import ClearLedMessage
from velbusaio.messages.fast_blinking_led import FastBlinkingLedMessage
from velbusaio.messages.set_led import SetLedMessage
from velbusaio.messages.slow_blinking_led import SlowBlinkingLedMessage
from velbusaio.messages.update_led_status import UpdateLedStatusMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class LedHandlersMixin(ChannelUpdateMixin):
    """Handlers for per-channel LED on/off and blink state."""

    async def _handle_led_status(
        self, message: UpdateLedStatusMessage, channel_offset: int
    ) -> None:
        """Handle LED status update messages."""
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.led_slow_blinking:
                await self._update_channel(channel, {"led_state": "slow"})
            elif channel_id in message.led_fast_blinking:
                await self._update_channel(channel, {"led_state": "fast"})
            elif channel_id in message.led_on:
                await self._update_channel(channel, {"led_state": "on"})
            else:
                await self._update_channel(channel, {"led_state": "off"})

    async def _handle_set_led(
        self, message: SetLedMessage, channel_offset: int
    ) -> None:
        """Handle set LED messages."""
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.leds:
                await self._update_channel(channel, {"led_state": "on"})

    async def _handle_clear_led(
        self, message: ClearLedMessage, channel_offset: int
    ) -> None:
        """Handle clear LED messages."""
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.leds:
                await self._update_channel(channel, {"led_state": "off"})

    async def _handle_slow_blinking_led(
        self, message: SlowBlinkingLedMessage, channel_offset: int
    ) -> None:
        """Handle slow blinking LED messages."""
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.leds:
                await self._update_channel(channel, {"led_state": "slow"})

    async def _handle_fast_blinking_led(
        self, message: FastBlinkingLedMessage, channel_offset: int
    ) -> None:
        """Handle fast blinking LED messages."""
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.leds:
                await self._update_channel(channel, {"led_state": "fast"})
