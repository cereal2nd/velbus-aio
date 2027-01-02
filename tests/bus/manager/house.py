"""Modules in the shape of a real Manager response, and a controller connected to them.

The numbers, channel types and property names are those of the Manager. The names of
rooms and devices are invented.
"""

from __future__ import annotations

from typing import Any

from fake_manager import FakeManager

from velbusaio.channels import Channel
from velbusaio.controller import Velbus
from velbusaio.module import Module

BUTTON = {"LongPressed": False, "Pressed": False, "Released": True}
COUNTER = {
    **BUTTON,
    "ActualCounter": 0.0,
    "ActualCounterWithSign": "0",
    "CounterEnabled": False,
    "PulseCounter": 0.0,
    "TotalCounter": 0.0,
}
RELAY = {"Led": "Off", "On": False, "Timer": False}
RELAY_SETTING = {"Normal": True, "Inhibit": False, "Forced": False, "Disabled": False}
RELAY_SETTING_20 = {"Inhibit": False, "ForcedUp": False, "ForcedDown": False}
DIMMER = {"Brightness": 0, "Led": "Off", "On": False}
DIMMER_SETTING_20 = {"Normal": True, "Inhibit": False, "Forced": False, "Locked": False}
BLIND = {
    "Halt": True,
    "Up": False,
    "Down": False,
    "Position": 0,
    "Normal": True,
    "Locked": False,
    "Forced": False,
    "ForcedUp": False,
    "ForcedDown": False,
    "Inhibit": False,
    "InhibitUp": False,
    "InhibitDown": False,
}
THERMOSTAT = {
    "Temperature": 20.5,
    "MinTemperature": 18.0,
    "MaxTemperature": 23.0,
    "TargetTemperature": 21.0,
    "TemperatureMode": "HeatComfort",
    "Cooling": False,
    "Heating": True,
    "HasThermostat": True,
    "Locked": False,
}
THERMOSTAT_OUTPUTS = (
    "Heater",
    "Boost",
    "Pump",
    "Cooler",
    "Alarm 1",
    "Alarm 2",
    "Alarm 3",
    "Alarm 4",
)


def channel(
    thing_id: str,
    number: int,
    channel_type: str,
    name: str,
    properties: dict[str, Any],
) -> dict[str, Any]:
    """Return one channel."""
    return {
        "id": thing_id,
        "type": "velbuschannel",
        "channelId": number,
        "name": name,
        "channelType": channel_type,
        "isVirtual": False,
        "isVisible": True,
        "state": "Created",
        "addressIdx": 0,
        "properties": dict(properties),
    }


def module(
    module_type: str,
    channels: list[dict[str, Any]],
    *,
    address: int = 0x10,
    sub_addresses: tuple[int, ...] = (),
    properties: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return one module; its thing ID is ``MOD`` and its type."""
    subs = [*sub_addresses, *[0xFF] * (4 - len(sub_addresses))]
    thing_id = f"MOD{module_type}"
    return {
        "id": thing_id,
        "type": "velbusmodule",
        "mainAddress": address,
        "subAddresses": subs,
        "addresses": [address, *subs],
        "name": f"{module_type} in the hall",
        "moduleType": module_type,
        "serialNumber": str(1000 + address),
        "buildNumber": "2210",
        "channels": [{**item, "parentId": thing_id} for item in channels],
        "state": "Created",
        "attributes": [],
        "properties": properties or {},
    }


def buttons(first: int, last: int) -> list[dict[str, Any]]:
    """Return a row of push buttons."""
    return [
        channel(f"BTN{num}", num, "Pushbutton", f"Button {num}", BUTTON)
        for num in range(first, last + 1)
    ]


def thermostat(first: int) -> list[dict[str, Any]]:
    """Return a temperature sensor and the thermostat outputs that follow it."""
    return [
        channel("TEMP", first, "Temperature", "Living room", THERMOSTAT),
        *(
            channel(f"OUT{num}", first + num, "Pushbutton", name, BUTTON)
            for num, name in enumerate(THERMOSTAT_OUTPUTS, start=1)
        ),
    ]


def outputs(
    channel_type: str, count: int, properties: dict[str, Any]
) -> list[dict[str, Any]]:
    """Return numbered outputs ``OUT1``, ``OUT2``..."""
    return [
        channel(f"OUT{num}", num, channel_type, f"Output {num}", properties)
        for num in range(1, count + 1)
    ]


class House:
    """A controller that is connected to a fake Manager with these modules."""

    def __init__(self, *modules: dict[str, Any]) -> None:
        """Describe the installation."""
        self.manager = FakeManager(
            {
                "gateways": [
                    {
                        "id": "GWLOCAL",
                        "type": "velbusgateway",
                        "name": "LocalVelbusGateway",
                        "isLocalGateway": True,
                        "state": "Connected",
                    }
                ],
                "modules": list(modules),
            }
        )
        self.velbus: Velbus

    async def start(self, cache_dir: str) -> None:
        """Connect and load the modules."""
        host, port = await self.manager.start()
        self.velbus = Velbus(f"manager://{host}:{port}", cache_dir=cache_dir)
        await self.velbus.connect()
        await self.velbus.start()

    async def stop(self) -> None:
        """Disconnect."""
        await self.velbus.stop()
        await self.manager.stop()

    @property
    def module(self) -> Module:
        """Return the first module."""
        return next(iter(self.velbus.get_modules().values()))

    def channel(self, number: int) -> Channel:
        """Return a channel of the first module by its velbusaio number."""
        return self.module.get_channels()[number]

    async def report(self, thing_id: str, **properties: Any) -> None:
        """Let the Manager report new values; it sends every property on its own."""
        backend = self.velbus.manager_backend
        assert backend is not None
        for name, value in properties.items():
            await backend._on_ws_message(
                {
                    "messageType": "propertyStatus",
                    "gatewayId": "GWLOCAL",
                    "thingId": thing_id,
                    "data": {name: value},
                }
            )
