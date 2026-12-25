"""Raw Messages.

:author: Maikel Punie <maikel.punie@gmail.com>
"""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ByteField, ComputedField, DeclarativeMessage

COMMAND_CODE = 0xA9

_SENSOR_MODE_SCALE: dict[int, float] = {
    0: 0.25,
    1: 5,
    2: 0.25,
    3: 0.5,
}
_SENSOR_MODE_UNIT: dict[int, str] = {
    0: "mV",
    1: "µA",
    2: "ohm",
    3: "µS",
}


def _parse_sensor_value(data: bytes) -> float:
    """Parse raw 24-bit sensor value and apply mode-dependent scaling."""
    raw = (data[2] << 16) | (data[3] << 8) | data[4]
    scale = _SENSOR_MODE_SCALE.get(data[1])
    return raw * scale if scale is not None else raw


@register(COMMAND_CODE)
class MeteoRawMessage(DeclarativeMessage):
    """Meteo Raw Message."""

    _command_code = COMMAND_CODE
    _priority = None
    _data_length = 6
    _generates_data_to_binary = False

    rain = ComputedField(
        parser=lambda data: (((data[0] << 8) | data[1]) / 32) * 0.1,
        default=0.0,
    )
    light = ComputedField(
        parser=lambda data: ((data[2] << 8) | data[3]) / 32,
        default=0.0,
    )
    wind = ComputedField(
        parser=lambda data: (((data[4] << 8) | data[5]) / 32) * 0.1,
        default=0.0,
    )


@register(COMMAND_CODE)
class SensorRawMessage(DeclarativeMessage):
    """Sensor Raw Message."""

    _command_code = COMMAND_CODE
    _priority = None
    _data_length = 5
    _generates_data_to_binary = False

    sensor = ByteField(0)
    mode = ByteField(1)
    value = ComputedField(parser=_parse_sensor_value, default=0.0)
    unit = ComputedField(
        parser=lambda data: _SENSOR_MODE_UNIT.get(data[1]),
        default=None,
    )
