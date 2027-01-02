"""Dimmer, slider, blind, and cover position handlers."""

from __future__ import annotations

from velbusaio.channels import Dimmer
from velbusaio.messages.blind_status import (
    BLIND_FORCED_DOWN,
    BLIND_FORCED_UP,
    BLIND_INHIBITED,
    BlindStatusMessage,
    BlindStatusNg20Message,
    BlindStatusNgMessage,
)
from velbusaio.messages.cover_position import CoverPosMessage
from velbusaio.messages.dimmer_channel_status import DimmerChannelStatusMessage
from velbusaio.messages.dimmer_module_status import DimmerModuleStatusMessage
from velbusaio.messages.dimmer_status import DimmerStatusMessage
from velbusaio.messages.slider_status import SliderStatusMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin


def _blind_overrides(setting: int) -> dict[str, bool]:
    """Translate the setting of a blind; for blinds "on" means up and "off" down."""
    return {
        "inhibit": setting in BLIND_INHIBITED,
        "forced_on": setting == BLIND_FORCED_UP,
        "forced_off": setting == BLIND_FORCED_DOWN,
    }


class DimmerBlindHandlersMixin(ChannelUpdateMixin):
    """Handlers for dimming levels, blinds, and cover travel."""

    async def _handle_dimmer_status(
        self, message: DimmerChannelStatusMessage | DimmerStatusMessage
    ) -> None:
        """Handle dimmer status messages."""
        channel = self._translate_channel_name(message.channel)
        updates: dict[str, object] = {"state": message.cur_dimmer_state()}
        if isinstance(message, DimmerChannelStatusMessage):
            updates.update(
                {
                    "inhibit": message.is_inhibited(),
                    "forced_on": message.is_forced_on(),
                    "forced_off": message.is_disabled(),
                    "disabled": message.is_disabled(),
                }
            )
        await self._update_channel(channel, updates)

    async def _handle_dimmer_module_status(
        self, message: DimmerModuleStatusMessage
    ) -> None:
        """Handle the status of all channels of a multi channel dimmer.

        The dim levels are left alone, they are reported by DimValueStatus.
        """
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id)
            if not isinstance(self._channels.get(channel), Dimmer):
                continue
            await self._update_channel(
                channel,
                {
                    "inhibit": message.is_inhibited(channel_id),
                    "forced_on": message.is_forced_on(channel_id),
                    "forced_off": message.is_forced_off(channel_id),
                    "disabled": message.is_program_disabled(channel_id),
                },
            )
        if "selected_program" in self._properties:
            await self._update_property(
                "selected_program",
                {"selected_program_str": message.selected_program_str},
            )

    async def _handle_slider_status(self, message: SliderStatusMessage) -> None:
        """Handle slider status messages."""
        channel = self._translate_channel_name(message.channel)
        await self._update_channel(channel, {"state": message.cur_slider_state()})

    async def _handle_blind_status_ng(self, message: BlindStatusNgMessage) -> None:
        """Handle blind status NG messages."""
        channel = self._translate_channel_name(message.channel)
        await self._update_channel(
            channel,
            {
                "state": message.status,
                "position": message.position,
                **_blind_overrides(message.setting),
            },
        )

    async def _handle_blind_status_ng20(self, message: BlindStatusNg20Message) -> None:
        """Handle blind status NG20 messages."""
        # The messages contain the status for both channels, so we need to update both channels
        for i in range(2):
            channel = self._translate_channel_name(message.channel[i])
            await self._update_channel(
                channel,
                {
                    "state": message.status[i],
                    "position": message.position[i],
                    **_blind_overrides(message.setting[i]),
                },
            )

    async def _handle_blind_status(self, message: BlindStatusMessage) -> None:
        """Handle blind status messages."""
        channel = self._translate_channel_name(message.channel)
        await self._update_channel(channel, {"state": message.status})

    async def _handle_cover_position(self, message: CoverPosMessage) -> None:
        """Handle cover position messages."""
        channel = self._translate_channel_name(message.channel)
        await self._update_channel(channel, {"position": message.position})
