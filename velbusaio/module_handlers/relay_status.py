"""Relay, forced/inhibit, and bus error status handlers."""

from __future__ import annotations

from velbusaio.channels import ForceInhibitSupport
from velbusaio.command_registry import commandRegistry
from velbusaio.messages.blind_status import BlindStatusNg20Message, BlindStatusNgMessage
from velbusaio.messages.bus_error_counter_status import BusErrorCounterStatusMessage
from velbusaio.messages.dimmer_channel_status import DimmerChannelStatusMessage
from velbusaio.messages.dimmer_module_status import DimmerModuleStatusMessage
from velbusaio.messages.module_status import (
    ModuleStatusGP4PirMessage,
    ModuleStatusMessage,
    ModuleStatusMessage2,
    ModuleStatusPirMessage,
)
from velbusaio.messages.module_status_request import ModuleStatusRequestMessage
from velbusaio.messages.override_command import OverrideCommandMessage
from velbusaio.messages.relay_status import (
    RelayStatusMessage,
    RelayStatusMessage2,
    RelayStatusMessage3,
)
from velbusaio.module_handlers._updates import ChannelUpdateMixin

# Status messages that tell which outputs are forced or inhibited, by command
_OVERRIDE_STATUS_MESSAGES = {
    0xB8: (DimmerChannelStatusMessage,),
    0xEC: (BlindStatusNgMessage, BlindStatusNg20Message),
    0xED: (
        ModuleStatusMessage,
        ModuleStatusMessage2,
        ModuleStatusPirMessage,
        ModuleStatusGP4PirMessage,
    ),
    0xEE: (DimmerModuleStatusMessage,),
    0xFB: (RelayStatusMessage, RelayStatusMessage3),
}
# Signum Manager does not pass on the overrides of these modules: VMB4RY, VMBGP1-20,
# VMBGP2-20, VMBGP4-20 and VMBGP4PIR-20
_NO_OVERRIDES_FROM_MANAGER = frozenset({0x08, 0x54, 0x55, 0x56, 0x5F})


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

    async def _handle_relay_status(self, message: RelayStatusMessage) -> None:
        """Handle relay status messages."""
        await self._update_channel(
            message.channel,
            {
                "on": message.is_on(),
                "inhibit": message.is_inhibited(),
                "forced_on": message.is_forced_on(),
                "forced_off": message.is_disabled(),
                "disabled": message.is_disabled(),
            },
        )

    async def _handle_relay_status2(self, message: RelayStatusMessage2) -> None:
        """Handle relay status 2 messages, which do not report overrides."""
        await self._update_channel(message.channel, {"on": message.is_on()})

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

    async def handle_override_command(self, message: OverrideCommandMessage) -> None:
        """Follow a forced or inhibit command, ours or from another controller.

        A module can refuse it, so ask for its status. Only if that status says nothing
        about overrides, assume that the module did what its manual promises.
        """
        if message.address != self._address:
            return  # the other addresses of a module only have push buttons
        outputs = [
            channel
            for channel in self._channels.values()
            if isinstance(channel, ForceInhibitSupport)
            and message.addresses(channel.get_channel_number())
        ]
        if not outputs:
            return
        if self._reports_overrides():
            request = ModuleStatusRequestMessage(self._address)
            request.channels = [channel.get_channel_number() for channel in outputs]
            await self._writer(request)
            return
        for channel in outputs:
            await channel.update(channel.assumed_override(message))

    def _reports_overrides(self) -> bool:
        """Return whether the status of this module tells which outputs are overridden."""
        if self.manager_transport_active():
            return self._type not in _NO_OVERRIDES_FROM_MANAGER
        return any(
            commandRegistry.get_command(code, self._type) in messages
            for code, messages in _OVERRIDE_STATUS_MESSAGES.items()
        )
