"""Tests for Signum property and module type mapping."""

from __future__ import annotations

from velbusaio.channels import Dimmer, Relay
from velbusaio.bus.manager.mapping import (
    map_module_properties,
    map_properties_to_update,
    parse_build_number,
    remap_channel_number,
    manager_module_type_to_code,
)


def test_manager_module_type_to_code() -> None:
    assert manager_module_type_to_code("VMB1RY") == 0x02
    assert manager_module_type_to_code("VMB4RYLD_20") == 0x26


def test_parse_build_number() -> None:
    assert parse_build_number(1247) == (12, 47)
    assert parse_build_number("1247") == (12, 47)


def test_map_relay_on() -> None:
    relay = Relay(
        module=None,  # type: ignore[arg-type]
        num=1,
        name="r",
        nameEditable=False,
        subDevice=False,
        writer=lambda m: None,  # type: ignore[arg-type, assignment]
        address=5,
    )
    updates = map_properties_to_update(relay, {"On": True})
    assert updates["on"] is True


def test_map_dimmer_brightness() -> None:
    dimmer = Dimmer(
        module=None,  # type: ignore[arg-type]
        num=1,
        name="d",
        nameEditable=False,
        subDevice=False,
        writer=lambda m: None,  # type: ignore[arg-type, assignment]
        address=5,
        slider_scale=100,
    )
    updates = map_properties_to_update(dimmer, {"Brightness": 50})
    assert updates["state"] == 50


def test_remap_default_identity() -> None:
    assert remap_channel_number(0x02, 3) == 3


def test_map_module_light_sensor_value() -> None:
    """Signum LightSensorValue maps to velbus spec key light_value."""
    updates = map_module_properties(
        module=None,  # type: ignore[arg-type]
        properties={"LightSensorValue": 123},
    )
    assert updates == {"light_value": {"cur": 123}}


def test_map_temperature_channel_properties() -> None:
    """Signum temperature fields map onto channel state (any key casing)."""
    updates = map_properties_to_update(
        channel=None,  # type: ignore[arg-type]
        properties={
            "temperature": 21.5,
            "minTemperature": 18.0,
            "maxTemperature": 24.0,
            "targetTemperature": 20.0,
            "temperatureMode": "HeatComfort",
        },
    )
    assert updates["cur"] == 21.5
    assert updates["min"] == 18.0
    assert updates["max"] == 24.0
    assert updates["target"] == 20.0
    assert updates["cmode"] == "comfort"


def test_map_sensor_number_measured_value() -> None:
    """VMB4AN may publish MeasuredSensorValue when SensorValue is absent."""
    updates = map_properties_to_update(
        channel=None,  # type: ignore[arg-type]
        properties={"MeasuredSensorValue": 19.75},
    )
    assert updates == {"cur": 19.75}


def test_map_module_psu_properties() -> None:
    """Signum PSU property names map to distinct module-spec sensor keys."""
    updates = map_module_properties(
        module=None,  # type: ignore[arg-type]
        properties={
            "Psu1Amperage": 1.25,
            "Psu2Voltage": 24.0,
            "PsuOutWattage": 150.5,
            "Psu1PctLoad": 42,
        },
    )
    assert updates == {
        "psu_current_1": {"cur": 1.25},
        "psu_voltage_2": {"cur": 24.0},
        "psu_power_out": {"cur": 150.5},
        "psu_load_1": {"cur": 42.0},
    }
