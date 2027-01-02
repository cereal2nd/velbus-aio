"""Counters through Signum Manager, which already converts pulses to real units."""

from __future__ import annotations

from typing import Any

from house import COUNTER, RELAY, House, buttons, channel, module, outputs
import pytest

from velbusaio.bus.manager import ManagerClient
from velbusaio.channels import ButtonCounter, Relay


def counter(number: int, rate: float, total: float, **other: Any) -> dict[str, Any]:
    """Return a counter that is in use."""
    return channel(
        f"CNT{number}",
        number,
        "Counter",
        f"Meter {number}",
        {
            **COUNTER,
            "CounterEnabled": True,
            "ActualCounter": rate,
            "TotalCounter": total,
            **other,
        },
    )


def units(rate: str, total: str) -> dict[str, str]:
    """Return the units that the Manager gives for a counter."""
    return {"ActualCounter": rate, "TotalCounter": total}


def readings(chan: object) -> dict[str, Any]:
    """Return what the sensors of Home Assistant show for a counter."""
    assert isinstance(chan, ButtonCounter)
    values = {
        "power": chan.get_counter_state(),
        "energy": chan.energy,
        "flow": (chan.get_state(), chan.get_counter_unit()),
        "gas": chan.get_counter_total(),
        "water": chan.get_counter_total(),
    }
    return {key: values[key] for key in chan.get_sensor_types()}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "rate", "total", "counter_units", "expected"),
    [
        ("VMB7IN", 742.0, 1234.56, ("W", "kWh"), {"power": 742, "energy": 1234.56}),
        ("VMB8IN_20", 742.0, 1234560, ("W", "Wh"), {"power": 742, "energy": 1234.56}),
        ("VMB7IN", 1.25, 310.4, ("m³/h", "m³"), {"flow": (1.25, "m³/h"), "gas": 310.4}),
        (
            "VMB7IN",
            480.0,
            91820.0,
            ("l/h", "l"),
            {"flow": (480.0, "L/h"), "water": 91820.0},
        ),
        # A new meter must not first appear as electricity.
        ("VMB7IN", 0.0, 0.0, ("m³/h", "m³"), {"flow": (0.0, "m³/h"), "gas": 0.0}),
        ("VMB7IN", 0.0, 0.0, ("W", "kWh"), {"power": 0, "energy": 0.0}),
    ],
)
async def test_counter_readings(
    start_house,
    module_type: str,
    rate: float,
    total: float,
    counter_units: tuple[str, str],
    expected: dict[str, Any],
) -> None:
    """The rate and the total are shown as the Manager reports them."""
    house = await start_house(
        module(module_type, [counter(1, rate, total)]),
        units={"CNT1": units(*counter_units)},
    )

    assert house.channel(1).get_categories() == ["sensor"]
    assert readings(house.channel(1)) == expected


@pytest.mark.asyncio
async def test_counter_follows_live_values(start_house) -> None:
    """Live messages do not repeat the unit."""
    house = await start_house(
        module("VMB8IN_20", [counter(1, 100.0, 5000)]),
        units={"CNT1": units("W", "Wh")},
    )

    await house.report("CNT1", ActualCounter=250.0)
    assert readings(house.channel(1)) == {"power": 250, "energy": 5.0}
    await house.report("CNT1", TotalCounter=5250)
    assert readings(house.channel(1)) == {"power": 250, "energy": 5.25}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("enabled", "counter_units"),
    [(False, ("W", "kWh")), (True, ("m/s", "m/s"))],
    ids=["disabled", "wind speed"],
)
async def test_other_inputs_stay_buttons(
    start_house, enabled: bool, counter_units: tuple[str, str]
) -> None:
    """An input that does not count, or counts something else, is a normal input."""
    house = await start_house(
        module(
            "VMB7IN",
            [counter(1, 3.0, 12.0, CounterEnabled=enabled), *buttons(5, 8)],
        ),
        units={"CNT1": units(*counter_units)},
    )
    await house.report("CNT1", ActualCounter=4.0, TotalCounter=13.0)

    chan = house.channel(1)
    assert isinstance(chan, ButtonCounter)
    assert chan.get_categories() == ["binary_sensor", "button"]
    assert chan.get_sensor_types() == []
    await house.report("CNT1", Released=False, Pressed=True)
    assert chan.is_closed() is True


@pytest.mark.asyncio
async def test_unit_is_read_again_on_rescan(start_house) -> None:
    """After a change in VelbusLink, a scan is enough to pick it up."""
    house = await start_house(
        module("VMB7IN", [counter(1, 2.0, 40.0)]), units={"CNT1": units("W", "kWh")}
    )
    assert readings(house.channel(1)) == {"power": 2, "energy": 40.0}

    house.manager.units["CNT1"] = units("m³/h", "m³")
    await house.velbus.scan()

    assert readings(house.channel(1)) == {"flow": (2.0, "m³/h"), "gas": 40.0}


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["disabled", "wind speed"])
async def test_counter_becomes_a_button_on_rescan(start_house, change: str) -> None:
    """What was known from before must not keep the counter alive."""
    house = await start_house(
        module("VMB7IN", [counter(1, 2.0, 40.0)]), units={"CNT1": units("W", "kWh")}
    )
    assert house.channel(1).get_categories() == ["sensor"]
    if change == "disabled":
        meter = house.manager.installation["modules"][0]["channels"][0]
        meter["properties"]["CounterEnabled"] = False
    else:
        house.manager.units["CNT1"] = units("m/s", "m/s")

    await house.velbus.scan()

    assert house.channel(1).get_categories() == ["binary_sensor", "button"]


@pytest.mark.asyncio
async def test_missing_thing_does_not_stop_the_snapshot(start_house, caplog) -> None:
    """Without a unit the counter stays an input, but everything else still loads."""
    meter = counter(1, 2.0, 40.0)
    house = await start_house(module("VMB7IN", [meter, *buttons(5, 8)]))
    house.manager.installation["modules"][0]["channels"][0] = {**meter, "id": "GONE"}
    house.manager.missing.add("GONE")

    await house.velbus.scan()

    assert house.channel(1).get_categories() == ["binary_sensor", "button"]
    assert house.channel(5).get_name() == "Button 5"
    assert "GONE" in caplog.text


@pytest.mark.asyncio
async def test_failed_lookup_keeps_the_known_unit(start_house) -> None:
    """A hiccup during a reconnect must not turn a counter into a button."""
    house = await start_house(
        module("VMB7IN", [counter(1, 2.0, 40.0)]), units={"CNT1": units("W", "kWh")}
    )

    house.manager.missing.add("CNT1")
    await house.velbus.scan()

    assert readings(house.channel(1)) == {"power": 2, "energy": 40.0}


@pytest.mark.asyncio
async def test_live_updates_while_units_are_read(tmp_path, monkeypatch) -> None:
    """Reading the units takes a request per counter; the rest is live by then."""
    relays = module("VMB4RYLD", outputs("Relay", 5, RELAY), address=0x20)
    house = House(relays, module("VMB7IN", [counter(1, 2.0, 40.0)]))
    house.manager.units = {"CNT1": units("W", "kWh")}
    get_thing = ManagerClient.get_thing

    async def switch_on_meanwhile(client: ManagerClient, thing_id: str) -> Any:
        await house.report("OUT1", On=True)
        return await get_thing(client, thing_id)

    monkeypatch.setattr(ManagerClient, "get_thing", switch_on_meanwhile)
    try:
        await house.start(str(tmp_path))
        relay = house.velbus.get_modules()[0x20].get_channels()[1]
        assert isinstance(relay, Relay)
        assert relay.is_on() is True
    finally:
        await house.stop()
