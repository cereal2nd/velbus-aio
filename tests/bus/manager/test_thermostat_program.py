"""Thermostat commands and program selection through Signum Manager."""

from __future__ import annotations

from house import buttons, module, thermostat
import pytest

from velbusaio.channels import Temperature
from velbusaio.properties import SelectedProgram


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "manager_number", "number"),
    [("VMBGPO", 33, 34), ("VMBEL4", 9, 9)],
)
async def test_thermostat_commands(
    start_house, module_type: str, manager_number: int, number: int
) -> None:
    """Commands go to the temperature sensor, not to push button 1."""
    house = await start_house(
        module(
            module_type, [*buttons(1, manager_number - 1), *thermostat(manager_number)]
        )
    )
    sensor = house.channel(number)
    assert isinstance(sensor, Temperature)

    await sensor.set_temp(21.5)
    await sensor.set_climate_mode("run")
    await sensor.set_preset("day")
    await sensor.set_mode("cool")
    await sensor.set_mode("heat")

    assert house.manager.dropped == []
    assert house.manager.executed == [
        ("TEMP", "CurrentTemperature", {"Temperature": 21.5}),
        ("TEMP", "SwitchToComfortMode", {}),
        ("TEMP", "SwitchToDayMode", {}),
        ("TEMP", "CoolingMode", {}),
        ("TEMP", "HeatingMode", {}),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("requested", "sent"), [(21, 21.0), (21.3, 21.5), (20.7, 20.5), (-4.2, -4.0)]
)
async def test_temperature_is_rounded_to_half_degrees(
    start_house, requested: float, sent: float
) -> None:
    """The Manager accepts other values, and then drops them without an error."""
    house = await start_house(module("VMBEL4", [*buttons(1, 8), *thermostat(9)]))

    await house.channel(9).set_temp(requested)

    assert house.manager.dropped == []
    assert house.manager.executed == [
        ("TEMP", "CurrentTemperature", {"Temperature": sent})
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("option", "program"),
    [
        ("none", "None"),
        ("summer", "Program1"),
        ("winter", "Program2"),
        ("holiday", "Program3"),
    ],
)
async def test_program_in_both_directions(
    start_house, option: str, program: str
) -> None:
    """The Manager numbers the programs, velbusaio names them."""
    house = await start_house(
        module("VMBEL4", buttons(1, 8), properties={"Program": program})
    )
    select = house.module.get_properties()["selected_program"]
    assert isinstance(select, SelectedProgram)
    assert select.get_selected_program() == option

    other = "Program1" if program != "Program1" else "Program2"
    await house.report("MODVMBEL4", Program=other)
    assert select.get_selected_program() != option

    await select.set_selected_program(option)
    assert house.manager.dropped == []
    assert house.manager.executed == [
        ("MODVMBEL4", "SelectProgram", {"ActiveProgram": program})
    ]
    assert select.get_selected_program() == option
