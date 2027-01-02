"""Channel name part handlers."""

from __future__ import annotations

from velbusaio.messages.channel_name_part1 import ChannelNamePart1Message
from velbusaio.messages.channel_name_part2 import ChannelNamePart2Message
from velbusaio.messages.channel_name_part3 import ChannelNamePart3Message
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class ChannelNameHandlersMixin(ChannelUpdateMixin):
    """Handlers for programmable channel name payloads."""

    async def _handle_channel_name_part1(
        self, message: ChannelNamePart1Message
    ) -> None:
        """Handle channel name part 1 messages."""
        await self._process_channel_name_message(1, message)
        await self._cache()

    async def _handle_channel_name_part2(
        self, message: ChannelNamePart2Message
    ) -> None:
        """Handle channel name part 2 messages."""
        await self._process_channel_name_message(2, message)
        await self._cache()

    async def _handle_channel_name_part3(
        self, message: ChannelNamePart3Message
    ) -> None:
        """Handle channel name part 3 messages."""
        await self._process_channel_name_message(3, message)
        await self._cache()

    async def _process_channel_name_message(
        self,
        part: int,
        message: ChannelNamePart1Message
        | ChannelNamePart2Message
        | ChannelNamePart3Message,
    ) -> None:
        channel = self._translate_channel_name(message.channel)
        if channel not in self._channels:
            return
        if self._channels[channel].set_name_part(part, message.name) and self.loaded:
            await self._channels[channel].status_update()
