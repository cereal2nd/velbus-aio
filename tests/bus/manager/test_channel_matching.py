"""Signum channels must end up at the velbusaio channel that does the same."""

from __future__ import annotations

from house import (
    RELAY,
    THERMOSTAT_OUTPUTS,
    buttons,
    channel,
    module,
    outputs,
    thermostat,
)
import pytest

from velbusaio.channels import Relay, Temperature, ThermostatChannel


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "manager_number", "number", "thermostat_outputs"),
    [
        ("VMBGP1", 9, 10, 8),
        ("VMBGP2", 9, 10, 8),
        ("VMBGP4", 9, 10, 8),
        ("VMBGP4PIR", 9, 10, 0),
        ("VMBGP1_2", 9, 10, 8),
        ("VMBGP2_2", 9, 10, 8),
        ("VMBGP4_2", 9, 10, 8),
        ("VMBGP4PIR_2", 9, 10, 8),
        ("VMBGPO", 33, 34, 6),
        ("VMBGPTC", 33, 34, 6),
        ("VMBGPOD", 33, 34, 8),
        ("VMBGPOD_2", 33, 34, 8),
        ("VMBGPO_20", 33, 34, 8),
        # These have the same numbers on both sides.
        ("VMBEL4", 9, 9, 8),
        ("VMBGP4_20", 9, 9, 8),
    ],
)
async def test_thermostat_of_panel(
    start_house,
    module_type: str,
    manager_number: int,
    number: int,
    thermostat_outputs: int,
) -> None:
    """Many panels have the sensor one channel higher than the Manager does."""
    house = await start_house(
        module(
            module_type,
            [*buttons(1, manager_number - 1), *thermostat(manager_number)],
            sub_addresses=(0x11, 0x12, 0x13, 0x14),
        )
    )

    sensor = house.channel(number)
    assert isinstance(sensor, Temperature)
    assert sensor.get_name() == "Living room"
    assert sensor.get_state() == 20.5
    assert sensor.get_climate_target() == 21.0

    found = {
        num: chan.get_name()
        for num, chan in house.module.get_channels().items()
        if isinstance(chan, ThermostatChannel)
    }
    assert found == dict(
        enumerate(THERMOSTAT_OUTPUTS[:thermostat_outputs], start=number + 1)
    )


@pytest.mark.asyncio
async def test_local_buttons_do_not_replace_relays(start_house) -> None:
    """A VMB4RY has relays 1 to 4, and the Manager adds local buttons 1 to 4."""
    house = await start_house(
        module("VMB4RY", [*outputs("Relay", 4, RELAY), *buttons(1, 4)])
    )

    relay = house.channel(2)
    assert isinstance(relay, Relay)
    assert relay.get_name() == "Output 2"

    await relay.turn_on()
    assert house.manager.executed == [("OUT2", "On", {})]

    await house.report("BTN2", Released=False, Pressed=True)
    assert relay.is_on() is False
    await house.report("OUT2", On=True)
    assert relay.is_on() is True


@pytest.mark.asyncio
async def test_button_does_not_replace_temperature(start_house) -> None:
    """Button 1 of a VMB1TS is its heater, which is not the sensor on channel 1."""
    house = await start_house(
        module(
            "VMB1TS",
            [
                channel("TEMP", 1, "Temperature", "Attic", {"Temperature": 12.5}),
                channel("BTN1", 1, "Pushbutton", "Heater", {"Pressed": False}),
            ],
        )
    )

    assert house.channel(1).get_name() == "Attic"
    await house.report("TEMP", Temperature=14.0)
    assert house.channel(1).get_state() == 14.0


@pytest.mark.asyncio
async def test_output_does_not_replace_an_alarm(start_house) -> None:
    """Output 42 of a VMBGPO-20 is not channel 42 of velbusaio, which is an alarm."""
    output = channel("OUT42", 42, "OpenCollector", "Lamp", {"On": False})
    house = await start_house(
        module(
            "VMBGPO_20",
            [*buttons(1, 32), *thermostat(33), output],
            sub_addresses=(0x11, 0x12, 0x13, 0x14),
        )
    )

    assert house.channel(42).get_name() == "Alarm 4"
