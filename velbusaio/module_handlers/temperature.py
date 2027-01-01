"""Temperature sensor and thermostat status handlers."""

from __future__ import annotations

from velbusaio.channels import Temperature as TemperatureChannelType
from velbusaio.helpers import keys_exists
from velbusaio.messages.sensor_temperature import SensorTemperatureMessage
from velbusaio.messages.temp_sensor_settings_part1 import TempSensorSettingsPart1
from velbusaio.messages.temp_sensor_settings_part2 import TempSensorSettingsPart2
from velbusaio.messages.temp_sensor_settings_part3 import TempSensorSettingsPart3
from velbusaio.messages.temp_sensor_settings_part4 import TempSensorSettingsPart4
from velbusaio.messages.temp_sensor_status import TempSensorStatusMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class TemperatureHandlersMixin(ChannelUpdateMixin):
    """Handlers for temperature sensor settings and live status."""

    async def _handle_sensor_temperature(
        self, message: SensorTemperatureMessage
    ) -> None:
        """Handle sensor temperature messages."""
        chan = self._translate_channel_name(self._data["TemperatureChannel"])
        temp_channel = self._channels.get(chan)
        if isinstance(temp_channel, TemperatureChannelType):
            await temp_channel.maybe_update_temperature(message.getCurTemp(), 1 / 64)
        await self._update_channel(
            chan,
            {
                "min": message.getMinTemp(),
                "max": message.getMaxTemp(),
            },
        )

    async def _handle_temp_sensor_settings(
        self,
        message: (
            TempSensorSettingsPart1
            | TempSensorSettingsPart2
            | TempSensorSettingsPart3
            | TempSensorSettingsPart4
        ),
    ) -> None:
        """Handle temperature sensor settings Part1-4 replies."""
        if self._temp_settings is not None:
            self._temp_settings.feed_message(message)

    async def _handle_temp_sensor_status(
        self, message: TempSensorStatusMessage
    ) -> None:
        """Handle temperature sensor status messages."""
        chan = self._translate_channel_name(self._data["TemperatureChannel"])
        if chan in self._channels:
            await self._update_channel(
                chan,
                {
                    "target": message.target_temp,
                    "cmode": message.mode_str,
                    "cstatus": message.status_str,
                    "sleep_timer": message.sleep_timer,
                    "cool_mode": message.cool_mode,
                },
            )
            temp_channel = self._channels[chan]
            if isinstance(temp_channel, TemperatureChannelType):
                await temp_channel.maybe_update_temperature(message.current_temp, 1 / 2)

        # Update thermostat channels.
        # The spec channel names differ between module generations: the older
        # modules (VMBEL1/2/4, VMBGP*, VMBGPO, ...) use the short names
        # ("Boost", "Alarm 1"), while the "-20" variants use the long names
        # ("Boost heater/cooler", "Temperature alarm 1"). Map both so the
        # boost/alarm binary sensors stay in sync on every module.
        channel_name_to_msg_prop_map = {
            "Heater": "heater",
            "Boost": "boost",
            "Boost heater/cooler": "boost",
            "Pump": "pump",
            "Cooler": "cooler",
            "Alarm 1": "alarm1",
            "Alarm 2": "alarm2",
            "Alarm 3": "alarm3",
            "Alarm 4": "alarm4",
            "Temperature alarm 1": "alarm1",
            "Temperature alarm 2": "alarm2",
            "Temperature alarm 3": "alarm3",
            "Temperature alarm 4": "alarm4",
        }
        for channel_str in self._data["Channels"]:
            if (
                keys_exists(self._data, "Channels", channel_str, "Type")
                and self._data["Channels"][channel_str]["Type"] == "ThermostatChannel"
            ):
                channel = self._translate_channel_name(channel_str)
                channel_name = self._data["Channels"][channel_str]["Name"]
                if (
                    channel in self._channels
                    and channel_name in channel_name_to_msg_prop_map
                ):
                    await self._update_channel(
                        channel,
                        {
                            "closed": getattr(
                                message, channel_name_to_msg_prop_map[channel_name]
                            )
                        },
                    )
