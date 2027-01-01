"""Inbound message routing for module handlers."""

from __future__ import annotations

import inspect

from velbusaio.message import Message
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class MessageDispatchMixin(ChannelUpdateMixin):
    """Route inbound bus messages to typed handlers."""

    async def on_message(self, message: Message) -> None:
        """Process received message."""
        self._log.debug(f"RX: {message}")
        _channel_offset = self.calc_channel_offset(message.address)

        # Use dispatch table for message handling
        handler = self._message_handlers.get(type(message))
        if handler:
            # Check if handler needs channel_offset parameter
            sig = inspect.signature(handler)
            if "channel_offset" in sig.parameters:
                await handler(message, _channel_offset)
            else:
                await handler(message)

        # Notify status
        self._got_status.set()
