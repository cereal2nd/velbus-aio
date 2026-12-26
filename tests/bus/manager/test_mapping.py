"""Tests for Signum property and module type mapping."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from velbusaio.bus.manager.effects import ManagerSendContext, apply_command_effect
from velbusaio.bus.manager.mapping import (
    manager_module_type_to_code,
    map_module_properties,
    map_properties_to_update,
    parse_build_number,
    remap_channel_number,
)
from velbusaio.channels import Dimmer, Relay
from velbusaio.command_effects import SetBrightness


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


def test_map_logarithmic_dimmer_brightness() -> None:
    """Signum already translates logarithmic dimmers to 0..100%; store directly."""
    dimmer = Dimmer(
        module=None,  # type: ignore[arg-type]
        num=1,
        name="dali",
        nameEditable=False,
        subDevice=False,
        writer=lambda m: None,  # type: ignore[arg-type, assignment]
        address=5,
        slider_scale=254,
        logarithmic=True,
    )
    assert map_properties_to_update(dimmer, {"Brightness": 0})["state"] == 0
    assert map_properties_to_update(dimmer, {"Brightness": 0.5})["state"] == 1
    assert map_properties_to_update(dimmer, {"Brightness": 1})["state"] == 1
    assert map_properties_to_update(dimmer, {"Brightness": 25})["state"] == 25
    assert map_properties_to_update(dimmer, {"Brightness": 50})["state"] == 50
    assert map_properties_to_update(dimmer, {"Brightness": 75})["state"] == 75
    assert map_properties_to_update(dimmer, {"Brightness": 98})["state"] == 98
    assert map_properties_to_update(dimmer, {"Brightness": 99})["state"] == 99
    assert map_properties_to_update(dimmer, {"Brightness": 100})["state"] == 100


@pytest.mark.asyncio
async def test_set_brightness_effect_direct_percent() -> None:
    """Direct percentage SetBrightness (from Dimmer under Manager) skips raw conversion."""
    dimmer = Dimmer(
        module=None,  # type: ignore[arg-type]
        num=1,
        name="dali",
        nameEditable=False,
        subDevice=False,
        writer=lambda m: None,  # type: ignore[arg-type, assignment]
        address=5,
        slider_scale=254,
        logarithmic=True,
    )
    module = MagicMock()
    module.get_channels.return_value = {1: dimmer}
    backend = MagicMock()
    backend.controller.get_module.return_value = module
    backend.thing_id_for.return_value = "DALI_CH1"
    backend.client.invoke_action = AsyncMock()

    ctx = ManagerSendContext(backend=backend)
    await apply_command_effect(
        5, SetBrightness(channel=1, level=50, is_percent=True), ctx
    )
    await apply_command_effect(
        5, SetBrightness(channel=1, level=75, is_percent=True), ctx
    )

    assert backend.client.invoke_action.await_args_list == [
        (("DALI_CH1", "Brightness", {"Brightness": 50}), {}),
        (("DALI_CH1", "Brightness", {"Brightness": 75}), {}),
    ]


@pytest.mark.asyncio
async def test_set_brightness_effect_logarithmic_dimmer() -> None:
    """Raw bus SetBrightness (is_percent=False) converts raw DALI levels via the log curve."""
    dimmer = Dimmer(
        module=None,  # type: ignore[arg-type]
        num=1,
        name="dali",
        nameEditable=False,
        subDevice=False,
        writer=lambda m: None,  # type: ignore[arg-type, assignment]
        address=5,
        slider_scale=254,
        logarithmic=True,
    )
    module = MagicMock()
    module.get_channels.return_value = {1: dimmer}
    backend = MagicMock()
    backend.controller.get_module.return_value = module
    backend.thing_id_for.return_value = "DALI_CH1"
    backend.client.invoke_action = AsyncMock()

    ctx = ManagerSendContext(backend=backend)
    await apply_command_effect(5, SetBrightness(channel=1, level=203), ctx)

    backend.client.invoke_action.assert_awaited_once_with(
        "DALI_CH1", "Brightness", {"Brightness": 25}
    )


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
