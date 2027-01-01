"""Raw sensor, counter, dim-value, and PSU handlers."""

from __future__ import annotations

from velbusaio.led_pwm import handle_dim_value_status
from velbusaio.messages.counter_value import CounterValueMessage
from velbusaio.messages.dim_value_status import DimValueStatus
from velbusaio.messages.psu_load import PsuLoadMessage
from velbusaio.messages.psu_values import PsuValuesMessage
from velbusaio.messages.raw import MeteoRawMessage, SensorRawMessage
from velbusaio.module_handlers._updates import ChannelUpdateMixin


class SensorPsuHandlersMixin(ChannelUpdateMixin):
    """Handlers for environmental sensors, energy counters, and PSU telemetry."""

    async def _handle_meteo_raw(self, message: MeteoRawMessage) -> None:
        """Handle meteo raw messages."""
        await self._update_channel(11, {"cur": message.rain})
        await self._update_channel(12, {"cur": message.light})
        await self._update_channel(13, {"cur": message.wind})

    async def _handle_sensor_raw(self, message: SensorRawMessage) -> None:
        """Handle sensor raw messages."""
        await self._update_channel(
            message.sensor, {"cur": message.value, "unit": message.unit}
        )

    async def _handle_counter_value(self, message: CounterValueMessage) -> None:
        """Handle counter value messages."""
        await self._update_channel(
            message.channel, {"power": message.power, "energy": message.energy}
        )

    async def _handle_dim_value_status(self, message: DimValueStatus) -> None:
        """Handle dim value status messages."""
        if self.get_type() == 0x06 and self._data.get("LedPwm"):
            await handle_dim_value_status(self, message)
            return
        for channel, dim_value in message.iter_channel_values():
            await self._update_channel(channel, {"state": dim_value})

    async def _handle_psu_load(self, message: PsuLoadMessage) -> None:
        """Handle PSU load messages."""
        await self._update_property("psu_load_out", {"cur": message.out})
        await self._update_property("psu_load_1", {"cur": message.load_1})
        await self._update_property("psu_load_2", {"cur": message.load_2})

    async def _handle_psu_values(self, message: PsuValuesMessage) -> None:
        """Handle PSU values messages."""
        suffix = "out" if message.channel == 3 else f"{message.channel}"
        await self._update_property(f"psu_power_{suffix}", {"cur": message.watt})
        await self._update_property(f"psu_voltage_{suffix}", {"cur": message.volt})
        await self._update_property(f"psu_current_{suffix}", {"cur": message.amp})
