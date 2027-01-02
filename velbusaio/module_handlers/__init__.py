"""Inbound message dispatch and handlers for Velbus modules."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from velbusaio.message import Message
from velbusaio.messages.blind_status import (
    BlindStatusMessage,
    BlindStatusNg20Message,
    BlindStatusNgMessage,
)
from velbusaio.messages.bus_error_counter_status import BusErrorCounterStatusMessage
from velbusaio.messages.cancel_forced_off import CancelForcedOff, CancelForcedOffBitmask
from velbusaio.messages.cancel_forced_on import CancelForcedOn, CancelForcedOnBitmask
from velbusaio.messages.cancel_inhibit import CancelInhibit, CancelInhibitBitmask
from velbusaio.messages.channel_name_part1 import (
    ChannelNamePart1Message,
    ChannelNamePart1Message2,
    ChannelNamePart1Message3,
)
from velbusaio.messages.channel_name_part2 import (
    ChannelNamePart2Message,
    ChannelNamePart2Message2,
    ChannelNamePart2Message3,
)
from velbusaio.messages.channel_name_part3 import (
    ChannelNamePart3Message,
    ChannelNamePart3Message2,
    ChannelNamePart3Message3,
)
from velbusaio.messages.clear_led import ClearLedMessage
from velbusaio.messages.counter_status import CounterStatusMessage
from velbusaio.messages.counter_value import CounterValueMessage
from velbusaio.messages.cover_position import CoverPosMessage
from velbusaio.messages.dim_value_status import DimValueStatus
from velbusaio.messages.dimmer_channel_status import DimmerChannelStatusMessage
from velbusaio.messages.dimmer_module_status import DimmerModuleStatusMessage
from velbusaio.messages.dimmer_status import DimmerStatusMessage
from velbusaio.messages.fast_blinking_led import FastBlinkingLedMessage
from velbusaio.messages.forced_off import ForcedOff, ForcedOffBitmask
from velbusaio.messages.forced_on import ForcedOn, ForcedOnBitmask
from velbusaio.messages.inhibit import Inhibit, InhibitBitmask
from velbusaio.messages.memory_data import MemoryDataMessage
from velbusaio.messages.memory_data_block import MemoryDataBlockMessage
from velbusaio.messages.module_status import (
    ModuleStatusGP4PirMessage,
    ModuleStatusMessage,
    ModuleStatusMessage2,
    ModuleStatusPirMessage,
)
from velbusaio.messages.psu_load import PsuLoadMessage
from velbusaio.messages.psu_values import PsuValuesMessage
from velbusaio.messages.push_button_status import PushButtonStatusMessage
from velbusaio.messages.raw import MeteoRawMessage, SensorRawMessage
from velbusaio.messages.relay_status import (
    RelayStatusMessage,
    RelayStatusMessage2,
    RelayStatusMessage3,
)
from velbusaio.messages.sensor_temperature import SensorTemperatureMessage
from velbusaio.messages.set_led import SetLedMessage
from velbusaio.messages.slider_status import SliderStatusMessage
from velbusaio.messages.slow_blinking_led import SlowBlinkingLedMessage
from velbusaio.messages.temp_sensor_settings_part1 import TempSensorSettingsPart1
from velbusaio.messages.temp_sensor_settings_part2 import TempSensorSettingsPart2
from velbusaio.messages.temp_sensor_settings_part3 import TempSensorSettingsPart3
from velbusaio.messages.temp_sensor_settings_part4 import TempSensorSettingsPart4
from velbusaio.messages.temp_sensor_status import TempSensorStatusMessage
from velbusaio.messages.update_led_status import UpdateLedStatusMessage
from velbusaio.module_handlers.buttons_modules import ButtonModuleStatusHandlersMixin
from velbusaio.module_handlers.channel_names import ChannelNameHandlersMixin
from velbusaio.module_handlers.dimmer_blind import DimmerBlindHandlersMixin
from velbusaio.module_handlers.dispatch import MessageDispatchMixin
from velbusaio.module_handlers.leds import LedHandlersMixin
from velbusaio.module_handlers.memory import MemoryHandlersMixin
from velbusaio.module_handlers.relay_status import RelayStatusHandlersMixin
from velbusaio.module_handlers.sensors_psu import SensorPsuHandlersMixin
from velbusaio.module_handlers.temperature import TemperatureHandlersMixin

__all__ = ["ModuleMessageHandlersMixin"]


class ModuleMessageHandlersMixin(
    MessageDispatchMixin,
    SensorPsuHandlersMixin,
    DimmerBlindHandlersMixin,
    LedHandlersMixin,
    ButtonModuleStatusHandlersMixin,
    TemperatureHandlersMixin,
    RelayStatusHandlersMixin,
    MemoryHandlersMixin,
    ChannelNameHandlersMixin,
):
    """Mixin: wire-format command handlers and dispatch for :class:`~velbusaio.module.Module`."""

    def _build_message_handlers(
        self,
    ) -> dict[type[Message], Callable[..., Awaitable[None]]]:
        """Build dispatch table for message handlers."""
        return {
            # Channel name messages
            ChannelNamePart1Message: self._handle_channel_name_part1,
            ChannelNamePart1Message2: self._handle_channel_name_part1,
            ChannelNamePart1Message3: self._handle_channel_name_part1,
            ChannelNamePart2Message: self._handle_channel_name_part2,
            ChannelNamePart2Message2: self._handle_channel_name_part2,
            ChannelNamePart2Message3: self._handle_channel_name_part2,
            ChannelNamePart3Message: self._handle_channel_name_part3,
            ChannelNamePart3Message2: self._handle_channel_name_part3,
            ChannelNamePart3Message3: self._handle_channel_name_part3,
            # Memory messages
            MemoryDataMessage: self._process_memory_data_message,
            MemoryDataBlockMessage: self._process_memory_data_block_message,
            # Status messages
            BusErrorCounterStatusMessage: self._handle_bus_error_counter,
            RelayStatusMessage: self._handle_relay_status,
            RelayStatusMessage2: self._handle_relay_status2,
            RelayStatusMessage3: self._handle_relay_status3,
            ForcedOn: self.handle_override_command,
            ForcedOnBitmask: self.handle_override_command,
            ForcedOff: self.handle_override_command,
            ForcedOffBitmask: self.handle_override_command,
            Inhibit: self.handle_override_command,
            InhibitBitmask: self.handle_override_command,
            CancelForcedOn: self.handle_override_command,
            CancelForcedOnBitmask: self.handle_override_command,
            CancelForcedOff: self.handle_override_command,
            CancelForcedOffBitmask: self.handle_override_command,
            CancelInhibit: self.handle_override_command,
            CancelInhibitBitmask: self.handle_override_command,
            # Temperature messages
            SensorTemperatureMessage: self._handle_sensor_temperature,
            TempSensorStatusMessage: self._handle_temp_sensor_status,
            TempSensorSettingsPart1: self._handle_temp_sensor_settings,
            TempSensorSettingsPart2: self._handle_temp_sensor_settings,
            TempSensorSettingsPart3: self._handle_temp_sensor_settings,
            TempSensorSettingsPart4: self._handle_temp_sensor_settings,
            # Button and module status messages
            PushButtonStatusMessage: self._handle_push_button_status,
            ModuleStatusMessage: self._handle_module_status,
            ModuleStatusMessage2: self._handle_module_status2,
            CounterStatusMessage: self._handle_counter_status,
            ModuleStatusPirMessage: self._handle_module_status_pir,
            ModuleStatusGP4PirMessage: self._handle_module_status_gp4_pir,
            # LED messages
            UpdateLedStatusMessage: self._handle_led_status,
            SetLedMessage: self._handle_set_led,
            ClearLedMessage: self._handle_clear_led,
            SlowBlinkingLedMessage: self._handle_slow_blinking_led,
            FastBlinkingLedMessage: self._handle_fast_blinking_led,
            # Dimmer and blind messages
            DimmerChannelStatusMessage: self._handle_dimmer_status,
            DimmerStatusMessage: self._handle_dimmer_status,
            DimmerModuleStatusMessage: self._handle_dimmer_module_status,
            SliderStatusMessage: self._handle_slider_status,
            BlindStatusNgMessage: self._handle_blind_status_ng,
            BlindStatusNg20Message: self._handle_blind_status_ng20,
            BlindStatusMessage: self._handle_blind_status,
            CoverPosMessage: self._handle_cover_position,
            # Sensor messages
            MeteoRawMessage: self._handle_meteo_raw,
            SensorRawMessage: self._handle_sensor_raw,
            CounterValueMessage: self._handle_counter_value,
            DimValueStatus: self._handle_dim_value_status,
            # PSU messages
            PsuLoadMessage: self._handle_psu_load,
            PsuValuesMessage: self._handle_psu_values,
        }
