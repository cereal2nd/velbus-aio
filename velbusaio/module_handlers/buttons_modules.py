"""Push-button, module status, counter, and PIR handlers."""

from __future__ import annotations

from velbusaio.channels import Button, ButtonCounter, Relay, Sensor
from velbusaio.helpers import keys_exists
from velbusaio.messages.counter_status import CounterStatusMessage
from velbusaio.messages.module_status import (
    ModuleStatusGP4PirMessage,
    ModuleStatusMessage,
    ModuleStatusMessage2,
    ModuleStatusPirMessage,
)
from velbusaio.messages.push_button_status import PushButtonStatusMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin

_PANEL_OUTPUT_CHANNEL = 18


class ButtonModuleStatusHandlersMixin(ChannelUpdateMixin):
    """Handlers for button edges, module status snapshots, and counters."""

    async def _update_panel_output(
        self,
        message: ModuleStatusMessage
        | ModuleStatusMessage2
        | ModuleStatusPirMessage
        | ModuleStatusGP4PirMessage,
    ) -> None:
        """Follow the lock of the open collector output, which only panels have."""
        output = self._channels.get(_PANEL_OUTPUT_CHANNEL)
        if isinstance(output, Relay) and message.address == self._address:
            await output.update({"forced_off": message.output_locked})

    async def _handle_push_button_status(
        self, message: PushButtonStatusMessage, channel_offset: int
    ) -> None:
        """Handle push button status messages."""
        _update_buttons = False
        for channel_types in self._data["Channels"]:
            if keys_exists(
                self._data, "Channels", channel_types, "Type"
            ) and self._data["Channels"][channel_types]["Type"] in (
                "Button",
                "Sensor",
                "ButtonCounter",
                "Relay",
            ):
                _update_buttons = True
                break
        if _update_buttons:
            for channel_id in range(1, 9):
                channel = self._translate_channel_name(channel_id + channel_offset)
                if channel_id in message.closed:
                    await self._update_channel(channel, {"closed": True, "on": True})
                if channel_id in message.closed_long:
                    await self._update_channel(channel, {"long": True})
                if channel_id in message.opened:
                    await self._update_channel(
                        channel, {"closed": False, "long": False, "on": False}
                    )

    async def _handle_module_status(
        self, message: ModuleStatusMessage, channel_offset: int
    ) -> None:
        """Handle module status messages."""
        await self._update_panel_output(message)
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.closed:
                await self._update_channel(channel, {"closed": True})
            elif channel in self._channels and isinstance(
                self._channels[channel], (Button, ButtonCounter)
            ):
                await self._update_channel(channel, {"closed": False})

    async def _handle_module_status2(
        self, message: ModuleStatusMessage2, channel_offset: int
    ) -> None:
        """Handle module status 2 messages."""
        await self._update_panel_output(message)
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            if channel_id in message.closed:
                await self._update_channel(channel, {"closed": True})
            elif channel in self._channels and isinstance(
                self._channels[channel], (Button, ButtonCounter)
            ):
                await self._update_channel(channel, {"closed": False})
            if channel_id in message.enabled:
                await self._update_channel(channel, {"enabled": True})
            elif channel in self._channels and isinstance(
                self._channels[channel], (Button, ButtonCounter)
            ):
                await self._update_channel(channel, {"enabled": False})
        await self._update_property(
            "selected_program",
            {"selected_program_str": message.selected_program_str},
        )

    async def _handle_counter_status(self, message: CounterStatusMessage) -> None:
        """Handle counter status messages."""
        channel_num = self._translate_channel_name(message.channel)
        channel_obj = self._channels.get(channel_num)
        if not isinstance(channel_obj, ButtonCounter):
            return
        updates: dict[str, int | float] = {
            "pulses": message.pulses,
            "counter": message.counter,
            "delay": message.delay,
        }
        if not channel_obj.is_gas() and not channel_obj.is_water():
            updates["power"] = round(message.watt, 2)
        await self._update_channel(channel_num, updates)

    async def _handle_module_status_pir(self, message: ModuleStatusPirMessage) -> None:
        """Handle PIR module status messages."""
        await self._update_panel_output(message)
        await self._update_property("light_value", {"cur": message.light_value})
        await self._update_channel(1, {"closed": message.dark})
        await self._update_channel(2, {"closed": message.light})
        await self._update_channel(3, {"closed": message.motion1})
        await self._update_channel(4, {"closed": message.light_motion1})
        await self._update_channel(5, {"closed": message.motion2})
        await self._update_channel(6, {"closed": message.light_motion2})
        if 7 in self._channels:
            await self._update_channel(7, {"closed": message.low_temp_alarm})
        if 8 in self._channels:
            await self._update_channel(8, {"closed": message.high_temp_alarm})
        await self._update_property(
            "selected_program",
            {"selected_program_str": message.selected_program_str},
        )

    async def _handle_module_status_gp4_pir(
        self, message: ModuleStatusGP4PirMessage, channel_offset: int
    ) -> None:
        """Handle GP4 PIR module status messages."""
        await self._update_panel_output(message)
        await self._update_property("light_value", {"cur": message.light_value})
        for channel_id in range(1, 9):
            channel = self._translate_channel_name(channel_id + channel_offset)
            await self._update_channel(
                channel, {"closed": channel_id in message.closed}
            )
            channel_obj = self._channels.get(channel)
            if isinstance(channel_obj, Button) and not isinstance(channel_obj, Sensor):
                await self._update_channel(
                    channel, {"enabled": channel_id in message.enabled}
                )
        await self._update_property(
            "selected_program",
            {"selected_program_str": message.selected_program_str},
        )
