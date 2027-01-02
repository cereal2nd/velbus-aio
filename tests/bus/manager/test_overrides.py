"""Forced and inhibit switches through Signum Manager."""

from __future__ import annotations

from typing import Any

from house import (
    BLIND,
    DIMMER,
    DIMMER_SETTING_20,
    RELAY,
    RELAY_SETTING,
    RELAY_SETTING_20,
    House,
    buttons,
    channel,
    module,
    outputs,
)
import pytest

from velbusaio.bus.manager import VelbusManagerError
from velbusaio.channels import ForceInhibitSupport
from velbusaio.config import ConfigParameter
from velbusaio.messages.forced_on import ForcedOn

PERMANENT = {"DurationDelay": 0xFFFFFF}
# The Manager names its actions after the bus commands, and these are crossed for
# blinds: what forces another output off, forces a blind up.
OUTPUT = {"inhibit": "Inhibit", "forced_on": "ForcedOn", "forced_off": "ForcedOff"}
COVER = {"inhibit": "Inhibit", "forced_up": "ForcedOff", "forced_down": "ForcedOn"}
LOCK = {"forced_off": "ForcedOff"}

NORMAL = {"inhibit": False, "forced_on": False, "forced_off": False}
INHIBITED = NORMAL | {"inhibit": True}
FORCED_ON = NORMAL | {"forced_on": True}
FORCED_OFF = NORMAL | {"forced_off": True}

CLASSIC_RELAY = module("VMB4RYLD", outputs("Relay", 5, RELAY | RELAY_SETTING))
RELAY_20 = module("VMB4RYLD_20", outputs("Relay", 8, RELAY | RELAY_SETTING_20))
CLASSIC_DIMMER = module("VMB4DC", outputs("Dimmer", 4, DIMMER | RELAY_SETTING))
DIMMER_20 = module("VMB8DC_20", outputs("Dimmer", 8, DIMMER | DIMMER_SETTING_20))
CLASSIC_BLIND = module("VMB2BLE", outputs("Blind", 2, BLIND))
BLIND_20 = module("VMB2BLE_20", outputs("Blind", 2, BLIND))
VMB4RY = module("VMB4RY", [*outputs("Relay", 4, RELAY), *buttons(1, 4)])


def panel(name: str) -> dict[str, Any]:
    """Return a panel with an open collector output."""
    output = channel(
        "OUT18", 18, "OpenCollector", "Lamp", {"On": False, "Locked": False}
    )
    return module(name, [*buttons(1, 8), output], sub_addresses=(0x11, 0x12))


def module_type(value: object) -> str | None:
    """Use module types in the test IDs."""
    return value.get("moduleType") if isinstance(value, dict) else None


def switches(house: House, number: int) -> dict[str, ConfigParameter]:
    """Return the override switches Home Assistant gets for a channel."""
    chan = house.channel(number)
    assert isinstance(chan, ForceInhibitSupport)
    return {
        param.key: param
        for param in chan.get_config_parameters()
        if param.entity and param.kind == "bool"
    }


def state(house: House, number: int) -> dict[str, bool]:
    """Return the override state of a channel."""
    chan = house.channel(number)
    assert isinstance(chan, ForceInhibitSupport)
    return {
        "inhibit": chan.is_inhibit(),
        "forced_on": chan.is_forced_on(),
        "forced_off": chan.is_forced_off(),
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("description", "number", "actions"),
    [
        (CLASSIC_RELAY, 3, OUTPUT),
        (RELAY_20, 8, OUTPUT),
        (CLASSIC_DIMMER, 4, OUTPUT),
        (DIMMER_20, 2, OUTPUT),
        (CLASSIC_BLIND, 2, COVER),
        (BLIND_20, 1, COVER),
        (VMB4RY, 2, OUTPUT),
        (panel("VMBEL4"), 18, LOCK),
        (panel("VMBGP4_20"), 18, LOCK),
    ],
    ids=module_type,
)
async def test_switches_call_actions(
    start_house, description: dict[str, Any], number: int, actions: dict[str, str]
) -> None:
    """Every switch calls an action and its cancel on the right channel."""
    house = await start_house(description)

    found = switches(house, number)
    assert set(found) == set(actions)
    for key, action in actions.items():
        house.manager.executed.clear()
        await found[key].set_value(True)
        await found[key].set_value(False)
        assert house.manager.executed == [
            (f"OUT{number}", action, PERMANENT),
            (f"OUT{number}", f"Cancel{action}", {}),
        ]
    assert house.manager.dropped == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("description", "number", "steps"),
    [
        (
            CLASSIC_RELAY,
            3,
            [
                ({"Inhibit": True}, INHIBITED),
                ({"Inhibit": False, "Forced": True}, FORCED_ON),
                ({"Forced": False, "Disabled": True}, FORCED_OFF),
                ({"Disabled": False, "Normal": True}, NORMAL),
            ],
        ),
        (
            RELAY_20,
            8,
            [
                ({"ForcedUp": True}, FORCED_ON),
                ({"ForcedDown": True}, FORCED_ON | {"forced_off": True}),
                ({"ForcedUp": False}, FORCED_OFF),
                ({"ForcedDown": False, "Inhibit": True}, INHIBITED),
            ],
        ),
        (
            CLASSIC_DIMMER,
            1,
            [
                ({"Forced": True}, FORCED_ON),
                ({"Forced": False, "Disabled": True}, FORCED_OFF),
            ],
        ),
        (
            DIMMER_20,
            1,
            [
                ({"Forced": True}, FORCED_ON),
                ({"Forced": False, "Locked": True}, FORCED_OFF),
            ],
        ),
        (
            BLIND_20,
            2,
            [
                ({"ForcedUp": True}, FORCED_ON),
                ({"ForcedUp": False, "ForcedDown": True}, FORCED_OFF),
                ({"ForcedDown": False, "InhibitUp": True}, INHIBITED),
                # Still inhibited, but without the preset: the order is the Manager's.
                ({"Inhibit": True, "InhibitUp": False}, INHIBITED),
                ({"Inhibit": False, "InhibitDown": True}, INHIBITED),
                ({"Locked": True, "InhibitDown": False}, NORMAL),
            ],
        ),
        (
            panel("VMBEL4"),
            18,
            [({"Locked": True}, FORCED_OFF), ({"Locked": False}, NORMAL)],
        ),
    ],
    ids=module_type,
)
async def test_state_follows_the_manager(
    start_house,
    description: dict[str, Any],
    number: int,
    steps: list[tuple[dict[str, bool], dict[str, bool]]],
) -> None:
    """Modules use different properties for the same override."""
    house = await start_house(description)
    assert state(house, number) == NORMAL

    for properties, expected in steps:
        await house.report(f"OUT{number}", **properties)
        assert state(house, number) == expected, properties


@pytest.mark.asyncio
async def test_state_from_snapshot(start_house) -> None:
    """An override that was set before the start is shown."""
    forced = channel(
        "OUT1", 1, "Relay", "Pump", RELAY | RELAY_SETTING | {"Disabled": True}
    )
    house = await start_house(module("VMB4RYLD", [forced]))

    assert state(house, 1) == FORCED_OFF


@pytest.mark.asyncio
async def test_command_alone_does_not_change_the_state(start_house) -> None:
    """A module can refuse a command, so wait for the Manager to report it."""
    house = await start_house(CLASSIC_RELAY)

    await switches(house, 1)["forced_on"].set_value(True)
    assert state(house, 1) == NORMAL

    await house.report("OUT1", Forced=True)
    assert state(house, 1) == FORCED_ON


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("description", "number"),
    [
        (VMB4RY, 1),
        (panel("VMBGP1_20"), 18),
        (panel("VMBGP2_20"), 18),
        (panel("VMBGP4_20"), 18),
        (panel("VMBGP4PIR_20"), 18),
    ],
    ids=module_type,
)
async def test_state_that_the_manager_does_not_report(
    start_house, description: dict[str, Any], number: int
) -> None:
    """For these modules the switch follows the command."""
    house = await start_house(description)

    for key, switch in switches(house, number).items():
        await switch.set_value(True)
        assert state(house, number) == NORMAL | {key: True}
        await switch.set_value(False)
        assert state(house, number) == NORMAL


@pytest.mark.asyncio
async def test_rejected_action_is_not_assumed_to_work(start_house) -> None:
    """A VMB4RY from before build 1105 does not have these actions."""
    house = await start_house(VMB4RY)
    house.manager.missing.add(("OUT1", "ForcedOn"))

    with pytest.raises(VelbusManagerError):
        await switches(house, 1)["forced_on"].set_value(True)

    assert state(house, 1) == NORMAL


@pytest.mark.asyncio
async def test_timed_command_keeps_its_time(start_house) -> None:
    """Messages sent by other code can have a limited time."""
    house = await start_house(RELAY_20)
    message = ForcedOn(house.module.get_address())
    message.channels = [2]
    message.delay_time = 60

    await house.velbus.send(message)

    assert house.manager.executed == [("OUT2", "ForcedOn", {"DurationDelay": 60})]
