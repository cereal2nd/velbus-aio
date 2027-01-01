"""Relay, forced/inhibit, and bus error status handlers."""

from __future__ import annotations

from velbusaio.messages.bus_error_counter_status import BusErrorCounterStatusMessage
from velbusaio.messages.cancel_forced_off import CancelForcedOff
from velbusaio.messages.cancel_forced_on import CancelForcedOn
from velbusaio.messages.cancel_inhibit import CancelInhibit
from velbusaio.messages.forced_off import ForcedOff
from velbusaio.messages.forced_on import ForcedOn
from velbusaio.messages.inhibit import Inhibit
from velbusaio.messages.relay_status import (
    RelayStatusMessage,
    RelayStatusMessage2,
    RelayStatusMessage3,
)
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class RelayStatusHandlersMixin(ChannelUpdateMixin):
    """Handlers for relay channel and bus diagnostics status messages."""

    async def _handle_bus_error_counter(
        self, message: BusErrorCounterStatusMessage
    ) -> None:
        """Handle bus error counter status messages."""
        await self._update_property(
            "bus_error_tx", {"cur": message.transmit_error_counter}
        )
        await self._update_property(
            "bus_error_rx", {"cur": message.receive_error_counter}
        )
        await self._update_property("bus_error_off", {"cur": message.bus_off_counter})

    async def _handle_relay_status(
        self, message: RelayStatusMessage | RelayStatusMessage2
    ) -> None:
        """Handle relay status messages."""
        await self._update_channel(
            message.channel,
            {
                "on": message.is_on(),
                "inhibit": message.is_inhibited(),
                "forced_on": message.is_forced_on(),
                "disabled": message.is_disabled(),
            },
        )

    async def _handle_relay_status3(self, message: RelayStatusMessage3) -> None:
        """Handle relay status 3 messages."""
        for channel in range(1, 9):
            await self._update_channel(
                channel,
                {
                    "on": message.is_on(channel),
                    "inhibit": message.is_inhibited(channel),
                    "forced_on": message.is_forced_on(channel),
                    "forced_off": message.is_forced_off(channel),
                    "disabled": message.is_program_disabled(channel),
                },
            )

    async def _handle_forced_on(self, message: ForcedOn) -> None:
        """Handle forced on messages."""
        await self._update_channel(
            message.channel,
            {"forced_on": True, "forced_off": False, "inhibit": False},
        )

    async def _handle_forced_off(self, message: ForcedOff) -> None:
        """Handle forced off messages."""
        await self._update_channel(
            message.channel,
            {"forced_on": False, "forced_off": True, "inhibit": False},
        )

    async def _handle_inhibit(self, message: Inhibit) -> None:
        """Handle inhibit messages."""
        await self._update_channel(
            message.channel,
            {"forced_on": False, "forced_off": False, "inhibit": True},
        )

    async def _handle_cancel_forced(
        self, message: CancelForcedOn | CancelForcedOff | CancelInhibit
    ) -> None:
        """Handle cancel forced/inhibit messages."""
        await self._update_channel(
            message.channel,
            {"forced_on": False, "forced_off": False, "inhibit": False},
        )
