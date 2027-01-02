"""Forced / inhibit commands and status, compared with the Velbus protocol manuals.

The bytes are copied by hand from https://github.com/velbus/moduleprotocol (commit
f46970d), so a wrong command code or channel encoding cannot hide behind the
library's own helpers.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from velbusaio.channels import ForceInhibitSupport
from velbusaio.command_registry import MODULE_DIRECTORY
from velbusaio.config import ConfigParameter
from velbusaio.const import PRIORITY_HIGH, PRIORITY_LOW
from velbusaio.controller import Velbus
from velbusaio.messages.dali_device_settings import DaliDeviceSetting, DeviceType
from velbusaio.module import Module
from velbusaio.raw_message import RawMessage

ADDRESS = 0x22

VMB4LEDPWM_20 = 0x06
VMB4RY = 0x08
VMB1RYS_20 = 0x0D
VMB4RYLD = 0x10
VMB4RYNO = 0x11
VMB4DC = 0x12
VMBDMI = 0x15
VMB1RYNO = 0x1B
VMB1BLE = 0x1C
VMB2BLE = 0x1D
VMB2DC_20 = 0x24
VMB4RYLD_20 = 0x26
VMB4RYNO_20 = 0x27
VMB1RYNOS = 0x29
VMB1BLS = 0x2E
VMBDMI_R = 0x2F
VMBEL1 = 0x34
VMBEL2 = 0x35
VMBEL4 = 0x36
VMBELPIR = 0x38
VMB1RYS = 0x41
VMBDALI = 0x45
VMBEL2PIR = 0x47
VMB4RYLD_10 = 0x48
VMB4RYNO_10 = 0x49
VMB2BLE_10 = 0x4A
VMB8DC_20 = 0x4B
VMBEL1_20 = 0x4F
VMBEL2_20 = 0x50
VMBEL4_20 = 0x51
VMBEL1PIR_20 = 0x53
VMBGP1_20 = 0x54
VMBGP2_20 = 0x55
VMBGP4_20 = 0x56
VMBDALI_20 = 0x5A
VMBEL2PIR_20 = 0x5C
VMBEL4PIR_20 = 0x5D
VMBGP4PIR_20 = 0x5F
VMB2BLE_20 = 0x61

# Override -> (command that starts it, command that cancels it)
OUTPUT = {
    "forced_off": (0x12, 0x13),
    "forced_on": (0x14, 0x15),
    "inhibit": (0x16, 0x17),
}
# The blind manuals describe 0x12 as "Forced up" and 0x14 as "Forced down".
BLIND = {
    "forced_up": (0x12, 0x13),
    "forced_down": (0x14, 0x15),
    "inhibit": (0x16, 0x17),
}
LOCK = {"forced_off": (0x12, 0x13)}


@dataclass(frozen=True)
class Manual:
    """What one protocol manual says about a module's override commands."""

    pdf: str
    commands: dict[str, tuple[int, int]]
    # Channel -> DATABYTE2 that addresses it
    channels: dict[int, int]


_RELAY_20 = Manual(
    "protocol_vmb4ryld_20_vmb4ryno_20_vmb1rys_20.pdf",
    OUTPUT,
    {1: 0x01, 2: 0x02, 3: 0x03, 4: 0x04, 5: 0x05, 6: 0x06, 7: 0x07, 8: 0x08},
)
_EL_PANEL = Manual(
    "protocol_vmbel1_vmbel1_20_vmbel2_vmbel2_20_vmbel4_vmbel4_20.pdf", LOCK, {18: 0x12}
)
_EL_PIR_PANEL = Manual(
    "protocol_vmbelpir_vmbel1pir_20_vmbel2pir_vmbel2pir_20.pdf", LOCK, {18: 0x12}
)
_GP_PANEL = Manual("protocol_vmbgp1_20_vmbgp2_20_vmbgp4_20.pdf", LOCK, {18: 0x12})
# DALI lights are found while the module runs; these three stand for all 64.
_DALI = Manual("protocol_vmbdali_vmbdali_20.pdf", LOCK, {1: 0x01, 16: 0x10, 64: 0x40})

MANUALS: dict[int, Manual] = {
    VMB4RY: Manual("protocol_vmb4ry.pdf", OUTPUT, {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08}),
    VMB4RYLD: Manual(
        "protocol_vmb4ryld.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB4RYLD_10: Manual(
        "protocol_vmb4ryld_10.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB4RYNO: Manual(
        "protocol_vmb4ryno.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB4RYNO_10: Manual(
        "protocol_vmb4ryno_10.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB1RYNO: Manual(
        "protocol_vmb1ryno.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB1RYNOS: Manual(
        "protocol_vmb1rynos.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB1RYS: Manual(
        "protocol_vmb1rys.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10},
    ),
    VMB4DC: Manual("protocol_vmb4dc.pdf", OUTPUT, {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08}),
    VMBDMI: Manual("protocol_vmbdmi.pdf", OUTPUT, {1: 0x01}),
    VMBDMI_R: Manual("protocol_vmbdmi_r.pdf", OUTPUT, {1: 0x01}),
    VMB1BLS: Manual("protocol_vmb1bls.pdf", BLIND, {1: 0x01}),
    VMB2BLE: Manual("protocol_vmb2ble.pdf", BLIND, {1: 0x01, 2: 0x02}),
    VMB2BLE_10: Manual("protocol_vmb2ble_10.pdf", BLIND, {1: 0x01, 2: 0x02}),
    VMB2BLE_20: Manual("protocol_vmb2ble_20.pdf", BLIND, {1: 0x01, 2: 0x02}),
    VMB1RYS_20: _RELAY_20,
    VMB4RYLD_20: _RELAY_20,
    VMB4RYNO_20: _RELAY_20,
    VMB2DC_20: Manual("protocol_vmb2dc_20.pdf", OUTPUT, {1: 0x01, 2: 0x02}),
    VMB4LEDPWM_20: Manual(
        "protocol_vmb4ledpwm_20.pdf", OUTPUT, {1: 0x01, 2: 0x02, 3: 0x03, 4: 0x04}
    ),
    VMB8DC_20: Manual(
        "protocol_vmb8dc_20.pdf",
        OUTPUT,
        {1: 0x01, 2: 0x02, 3: 0x03, 4: 0x04, 5: 0x05, 6: 0x06, 7: 0x07, 8: 0x08},
    ),
    VMBEL1: _EL_PANEL,
    VMBEL2: _EL_PANEL,
    VMBEL4: _EL_PANEL,
    VMBEL1_20: _EL_PANEL,
    VMBEL2_20: _EL_PANEL,
    VMBEL4_20: _EL_PANEL,
    VMBELPIR: Manual("protocol_vmbelpir.pdf", LOCK, {18: 0x12}),
    VMBEL2PIR: _EL_PIR_PANEL,
    VMBEL1PIR_20: _EL_PIR_PANEL,
    VMBEL2PIR_20: _EL_PIR_PANEL,
    VMBEL4PIR_20: Manual("protocol_vmbel4pir_20.pdf", LOCK, {18: 0x12}),
    VMBGP1_20: _GP_PANEL,
    VMBGP2_20: _GP_PANEL,
    VMBGP4_20: _GP_PANEL,
    VMBGP4PIR_20: Manual("protocol_vmbgp4pir_20.pdf", LOCK, {18: 0x12}),
    VMBDALI: _DALI,
    VMBDALI_20: _DALI,
}
# Velbus publishes no manual for this module.
WITHOUT_MANUAL = {VMB1BLE}

# No status frame of these modules tells whether an output is forced or inhibited.
SILENT = {VMB4RY, VMBDALI, VMBDALI_20}
REPORTING = [module_type for module_type in MANUALS if module_type not in SILENT]

NORMAL = {"inhibit": False, "forced_on": False, "forced_off": False}
INHIBITED = NORMAL | {"inhibit": True}
FORCED_ON = NORMAL | {"forced_on": True}
FORCED_OFF = NORMAL | {"forced_off": True}
# Blinds use the same flags: on is up, off is down.
FORCED_UP = FORCED_ON
FORCED_DOWN = FORCED_OFF
# The output of a panel can only be locked.
LOCKED = {"forced_off": True}
UNLOCKED = {"forced_off": False}


def module_name(module_type: object) -> str | None:
    """Use module names in the test IDs."""
    return MODULE_DIRECTORY.get(module_type) if isinstance(module_type, int) else None


class Bus:
    """One module on a raw bus; frames are queued instead of transmitted."""

    def __init__(self, velbus: Velbus, module: Module) -> None:
        self._velbus = velbus
        self.module = module

    @classmethod
    async def with_module(cls, module_type: int, cache_dir: str) -> Bus:
        velbus = Velbus("", cache_dir=cache_dir)
        await velbus.add_module(ADDRESS, module_type)
        module = velbus.get_module(ADDRESS)
        assert module is not None
        await module._load_default_channels()
        await module._load_properties()
        bus = cls(velbus, module)
        if module_type in (VMBDALI, VMBDALI_20):
            for channel in _DALI.channels:
                await bus.receive(
                    0xE8,
                    channel,
                    DaliDeviceSetting.DeviceType.value,
                    DeviceType.LedModule.value,
                )
        bus.sent()
        return bus

    def add_sub_addresses(self, *addresses: int) -> None:
        """Give the module more addresses."""
        self._velbus.add_submodules(self.module, dict(enumerate(addresses, start=1)))

    async def receive(
        self, *frame: int, priority: int = PRIORITY_LOW, to: int = ADDRESS
    ) -> None:
        """Deliver a frame that another device put on the bus."""
        await self._velbus.deliver_message(
            RawMessage(priority, to, False, bytes(frame))
        )

    def sent(self) -> list[RawMessage]:
        """Return and clear the frames the library queued."""
        backend = self._velbus.raw_backend
        assert backend is not None
        frames = []
        while not backend.send_queue.empty():
            frames.append(backend.send_queue.get_nowait())
        return frames

    def overrides(self, channel: int) -> dict[str, ConfigParameter]:
        """Return the override switches Home Assistant gets for a channel."""
        item = self.module.get_channels()[channel]
        assert isinstance(item, ForceInhibitSupport)
        return {
            param.key: param
            for param in item.get_config_parameters()
            if param.entity and param.kind == "bool"
        }

    def state(self, channel: int) -> dict[str, bool]:
        """Return the override state of a channel."""
        item = self.module.get_channels()[channel]
        assert isinstance(item, ForceInhibitSupport)
        return {
            "inhibit": item.is_inhibit(),
            "forced_on": item.is_forced_on(),
            "forced_off": item.is_forced_off(),
        }


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", MANUALS, ids=module_name)
async def test_commands_match_manual(module_type: int, tmp_path) -> None:
    """Every switch sends exactly the frame from the module's manual."""
    manual = MANUALS[module_type]
    bus = await Bus.with_module(module_type, str(tmp_path))

    for channel, channel_byte in manual.channels.items():
        switches = bus.overrides(channel)
        assert set(switches) == set(manual.commands)
        for key, (start, cancel) in manual.commands.items():
            await switches[key].set_value(True)
            assert bus.sent()[0] == RawMessage(
                PRIORITY_HIGH,
                ADDRESS,
                False,
                bytes([start, channel_byte, 0xFF, 0xFF, 0xFF]),
            ), (manual.pdf, channel, key)

            await switches[key].set_value(False)
            assert bus.sent()[0] == RawMessage(
                PRIORITY_HIGH, ADDRESS, False, bytes([cancel, channel_byte])
            ), (manual.pdf, channel, key)


@pytest.mark.asyncio
async def test_every_module_with_switches_has_a_manual(tmp_path) -> None:
    """A module that starts offering these switches must be added to the table."""
    offered: dict[int, set[int]] = {}
    for module_type in MODULE_DIRECTORY:
        bus = await Bus.with_module(module_type, str(tmp_path))
        channels = {
            num
            for num, channel in bus.module.get_channels().items()
            if isinstance(channel, ForceInhibitSupport) and bus.overrides(num)
        }
        if channels:
            offered[module_type] = channels

    assert set(offered) == set(MANUALS) | WITHOUT_MANUAL
    for module_type, manual in MANUALS.items():
        assert offered[module_type] == set(manual.channels), manual.pdf


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "frame", "expected"),
    [
        # 0xFB classic relays: DATABYTE2 relay bit, DATABYTE3 setting in bits 0-1
        (VMB4RYLD, "FB 04 00 01 80 00 00 00", {3: NORMAL}),
        (VMB4RYLD, "FB 04 01 00 00 00 00 00", {3: INHIBITED}),
        (VMB4RYLD, "FB 08 02 01 80 00 00 00", {4: FORCED_ON}),
        (VMB4RYLD, "FB 10 03 00 00 00 00 00", {5: FORCED_OFF}),
        (VMB1RYS, "FB 01 FE 01 80 00 00 00", {1: FORCED_ON}),
        # 0xB8 VMB4DC: same setting, DATABYTE4 is the dim value
        (VMB4DC, "B8 04 00 64 80 00 00 00", {3: NORMAL}),
        (VMB4DC, "B8 04 01 00 00 00 00 00", {3: INHIBITED}),
        (VMB4DC, "B8 08 02 64 80 00 00 00", {4: FORCED_ON}),
        (VMB4DC, "B8 08 03 00 00 00 00 00", {4: FORCED_OFF}),
        # 0xB8 VMBDMI(-R): bits 2-7 hold errors, the load type and the temperature
        (VMBDMI, "B8 01 40 32 80 00 00 00", {1: NORMAL}),
        (VMBDMI, "B8 01 41 00 00 00 00 00", {1: INHIBITED}),
        (VMBDMI_R, "B8 01 72 64 80 00 00 00", {1: FORCED_ON}),
        (VMBDMI_R, "B8 01 6B 00 00 00 00 00", {1: FORCED_OFF}),
        # 0xEC blinds: DATABYTE7 setting in bits 0-2
        (VMB2BLE, "EC 02 1E 00 00 32 00 00", {2: NORMAL}),
        (VMB2BLE, "EC 02 1E 00 00 32 01 00", {2: INHIBITED}),
        (VMB2BLE, "EC 02 1E 02 20 32 02 00", {2: INHIBITED}),
        (VMB2BLE, "EC 02 1E 01 20 32 03 00", {2: INHIBITED}),
        (VMB2BLE, "EC 01 1E 02 20 64 04 00", {1: FORCED_DOWN}),
        (VMB2BLE_10, "EC 01 1E 01 20 00 05 00", {1: FORCED_UP}),
        (VMB1BLS, "EC 01 1E 00 00 32 06 00", {1: NORMAL}),
        # 0xEC VMB2BLE-20: DATABYTE5 holds channel 1 in the low and 2 in the high nibble
        (VMB2BLE_20, "EC 00 32 32 00 00 00 00", {1: NORMAL, 2: NORMAL}),
        (VMB2BLE_20, "EC 12 64 00 54 00 00 00", {1: FORCED_DOWN, 2: FORCED_UP}),
        (VMB2BLE_20, "EC 00 32 32 31 00 00 00", {1: INHIBITED, 2: INHIBITED}),
        (VMB2BLE_20, "EC 00 32 32 26 00 00 00", {1: NORMAL, 2: INHIBITED}),
        # 0xFB -20 relays: one byte of channel bits per setting
        (VMB4RYLD_20, "FB 01 02 01 80 00 00 00", {1: FORCED_ON, 2: INHIBITED}),
        (VMB4RYLD_20, "FB 01 02 01 80 00 00 00", {3: NORMAL, 8: FORCED_OFF}),
        # 0xED panels: DATABYTE4 bit 6 is the lock of the output, the others are not
        (VMBEL1, "ED 00 01 40 00 00 00", {18: LOCKED}),
        (VMBEL4_20, "ED 01 0F B8 0F 00 03", {18: UNLOCKED}),
        (VMBGP4_20, "ED 00 0F C0 00 00 00", {18: LOCKED}),
        (VMBEL4PIR_20, "ED 10 0F 40 00 00 00 00", {18: LOCKED}),
        (VMBELPIR, "ED 04 01 40 00 00 00 00", {18: LOCKED}),
        (VMBELPIR, "ED 04 01 B8 FF 00 00 00", {18: UNLOCKED}),
        (VMBEL2PIR_20, "ED 04 03 C0 00 00 00 00", {18: LOCKED}),
        (VMBEL2PIR_20, "ED 04 03 B8 FF 00 00 00", {18: UNLOCKED}),
        (VMBGP4PIR_20, "ED 10 0F 40 00 00 00 00", {18: LOCKED}),
        (VMBGP4PIR_20, "ED 10 0F B8 FF 00 00 00", {18: UNLOCKED}),
        # 0xEE -20 dimmers: same layout as the -20 relays
        (VMB8DC_20, "EE 01 02 01 80 00 00 00", {1: FORCED_ON, 2: INHIBITED}),
        (VMB8DC_20, "EE 01 02 01 80 00 00 00", {3: NORMAL, 8: FORCED_OFF}),
    ],
    ids=module_name,
)
async def test_status_frame_sets_override_state(
    module_type: int, frame: str, expected: dict[int, dict[str, bool]], tmp_path
) -> None:
    """The override state comes from the bits the manual assigns to it."""
    bus = await Bus.with_module(module_type, str(tmp_path))
    for channel, state in expected.items():
        # Start from the opposite, so that clearing a flag is tested as well.
        await bus.module.update_channel(
            channel, {flag: not value for flag, value in state.items()}
        )

    await bus.receive(*bytes.fromhex(frame))

    for channel, state in expected.items():
        assert {flag: bus.state(channel)[flag] for flag in state} == state


@pytest.mark.asyncio
@pytest.mark.parametrize("timer_mode", range(8))
async def test_vmb4ry_timer_mode_is_not_an_override(timer_mode: int, tmp_path) -> None:
    """DATABYTE3 of the VMB4RY relay status is its timer mode, not a setting."""
    bus = await Bus.with_module(VMB4RY, str(tmp_path))

    await bus.receive(0xFB, 0x04, timer_mode, 0x04, 0x80, 0, 0, 0)

    assert bus.module.get_channels()[3].is_on()
    assert bus.state(3) == NORMAL


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", REPORTING, ids=module_name)
async def test_switch_asks_the_module_for_its_state(module_type: int, tmp_path) -> None:
    """A module can refuse a command, so only its own status counts."""
    manual = MANUALS[module_type]
    bus = await Bus.with_module(module_type, str(tmp_path))

    for channel in manual.channels:
        # Panels have one status for the whole module and ignore the channel byte.
        channel_bit = 0 if channel == 18 else 1 << (channel - 1)
        for switch in bus.overrides(channel).values():
            for value in (True, False):
                await switch.set_value(value)
                assert bus.sent()[1:] == [
                    RawMessage(PRIORITY_LOW, ADDRESS, False, bytes([0xFA, channel_bit]))
                ]
                assert bus.state(channel) == NORMAL


@pytest.mark.asyncio
async def test_refused_command_does_not_show_as_active(tmp_path) -> None:
    """A locked blind skips "forced up" and keeps reporting that it is locked."""
    bus = await Bus.with_module(VMB2BLE, str(tmp_path))

    await bus.overrides(1)["forced_up"].set_value(True)
    await bus.receive(0xEC, 0x01, 0x1E, 0x00, 0x00, 0x32, 0x06, 0x00)
    assert bus.state(1) == NORMAL

    await bus.overrides(1)["forced_up"].set_value(True)
    await bus.receive(0xEC, 0x01, 0x1E, 0x01, 0x20, 0x00, 0x05, 0x00)
    assert bus.state(1) == FORCED_UP


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", sorted(SILENT), ids=module_name)
async def test_silent_module_is_assumed_to_obey(module_type: int, tmp_path) -> None:
    """Without a status to go by, the switch follows the command."""
    manual = MANUALS[module_type]
    bus = await Bus.with_module(module_type, str(tmp_path))

    for channel in manual.channels:
        for key, switch in bus.overrides(channel).items():
            await switch.set_value(True)
            assert len(bus.sent()) == 1
            assert bus.state(channel) == NORMAL | {key: True}

            await switch.set_value(False)
            assert len(bus.sent()) == 1
            assert bus.state(channel) == NORMAL


@pytest.mark.asyncio
async def test_command_dropped_by_manager_is_not_assumed_to_work(
    tmp_path, monkeypatch
) -> None:
    """The Manager transport does not translate these commands."""
    bus = await Bus.with_module(VMB4RY, str(tmp_path))
    monkeypatch.setattr(bus.module, "manager_transport_active", lambda: True)

    await bus.overrides(1)["forced_on"].set_value(True)

    assert bus.state(1) == NORMAL


@pytest.mark.asyncio
async def test_vmb4ry_skips_weaker_overrides(tmp_path) -> None:
    """Forced on is skipped while forced off, inhibit while forced on or off."""
    bus = await Bus.with_module(VMB4RY, str(tmp_path))
    switches = bus.overrides(1)

    await switches["forced_on"].set_value(True)
    await switches["inhibit"].set_value(True)
    assert bus.state(1) == FORCED_ON

    await switches["forced_on"].set_value(False)
    await switches["forced_off"].set_value(True)
    await switches["forced_on"].set_value(True)
    await switches["inhibit"].set_value(True)
    assert bus.state(1) == FORCED_OFF


@pytest.mark.asyncio
async def test_cancel_leaves_other_overrides_alone(tmp_path) -> None:
    """Cancelling one override says nothing about the others."""
    bus = await Bus.with_module(VMB4RY, str(tmp_path))
    switches = bus.overrides(1)

    await switches["forced_off"].set_value(True)
    await switches["forced_on"].set_value(False)

    assert bus.state(1) == FORCED_OFF


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "start", "cancel", "expected"),
    [
        (VMB4RY, "14 04 FF FF FF", "15 04", {2: NORMAL, 3: FORCED_ON}),
        (VMB4RY, "12 05 FF FF FF", "13 05", {1: FORCED_OFF, 2: NORMAL, 3: FORCED_OFF}),
        (VMB4RY, "16 FF FF FF FF", "17 FF", dict.fromkeys(range(1, 5), INHIBITED)),
        (VMBDALI_20, "12 40 FF FF FF", "13 40", {16: NORMAL, 64: FORCED_OFF}),
        (VMBDALI, "12 FF FF FF FF", "13 FF", {1: FORCED_OFF, 64: FORCED_OFF}),
    ],
    ids=module_name,
)
async def test_command_from_another_controller_on_silent_module(
    module_type: int,
    start: str,
    cancel: str,
    expected: dict[int, dict[str, bool]],
    tmp_path,
) -> None:
    """Commands seen on the bus are decoded like our own; 0xFF means all channels."""
    bus = await Bus.with_module(module_type, str(tmp_path))

    await bus.receive(*bytes.fromhex(start), priority=PRIORITY_HIGH)
    for channel, state in expected.items():
        assert bus.state(channel) == state

    await bus.receive(*bytes.fromhex(cancel), priority=PRIORITY_HIGH)
    for channel in expected:
        assert bus.state(channel) == NORMAL
    assert bus.sent() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("delay", ["00 00 00", "00 00 0A"])
async def test_timed_command_is_not_remembered(delay: str, tmp_path) -> None:
    """A silent module does not say when a timed override ends; zero does nothing."""
    bus = await Bus.with_module(VMB4RY, str(tmp_path))

    await bus.receive(*bytes.fromhex(f"14 01 {delay}"), priority=PRIORITY_HIGH)

    assert bus.state(1) == NORMAL


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module_type", "frame", "status_request"),
    [
        (VMB4RYLD, "14 04 FF FF FF", "FA 04"),
        (VMB4RYLD, "13 FF", "FA 1F"),
        (VMB2BLE, "12 03 FF FF FF", "FA 03"),
        (VMB8DC_20, "16 03 FF FF FF", "FA 04"),
        (VMB2BLE_20, "15 FF", "FA 03"),
        (VMBEL1, "12 12 FF FF FF", "FA 00"),
        (VMBGP4_20, "13 FF", "FA 00"),
    ],
    ids=module_name,
)
async def test_command_from_another_controller_on_reporting_module(
    module_type: int, frame: str, status_request: str, tmp_path
) -> None:
    """The module may have refused it, so ask for the channels it addressed."""
    bus = await Bus.with_module(module_type, str(tmp_path))

    await bus.receive(*bytes.fromhex(frame), priority=PRIORITY_HIGH)

    assert bus.sent() == [
        RawMessage(PRIORITY_LOW, ADDRESS, False, bytes.fromhex(status_request))
    ]
    for channel in MANUALS[module_type].channels:
        assert bus.state(channel) == NORMAL


@pytest.mark.asyncio
async def test_locking_a_push_button_is_not_an_output_override(
    tmp_path, caplog
) -> None:
    """Panels share 0x12 between their buttons (1-8) and their output (18)."""
    bus = await Bus.with_module(VMBEL1, str(tmp_path))

    await bus.receive(0x12, 0x01, 0xFF, 0xFF, 0xFF, priority=PRIORITY_HIGH)

    assert bus.state(18) == NORMAL
    assert bus.sent() == []
    assert not caplog.records


@pytest.mark.asyncio
async def test_locking_a_whole_sub_address_is_not_an_output_override(tmp_path) -> None:
    """The other addresses of a panel only have push buttons."""
    bus = await Bus.with_module(VMBGP4_20, str(tmp_path))
    bus.add_sub_addresses(0x30, 0x31)

    await bus.receive(0x12, 0xFF, 0xFF, 0xFF, 0xFF, priority=PRIORITY_HIGH, to=0x30)
    await bus.receive(0xED, 0x00, 0x00, 0x40, 0xFF, 0x00, 0x00, to=0x30)

    assert bus.state(18) == NORMAL
    assert bus.sent() == []
