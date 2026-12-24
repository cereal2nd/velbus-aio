"""Tests for VmbDali module behavior and command registration."""

import logging

import pytest

import velbusaio.bus  # noqa: F401  # avoid pre-existing channels/module import cycle when run standalone
from velbusaio.channels import Dimmer
from velbusaio.command_registry import commandRegistry
from velbusaio.const import PRIORITY_LOW
from velbusaio.messages.dali_module_status import DaliModuleStatusMessage
from velbusaio.messages.dimmer_status import DimmerStatusMessage
from velbusaio.module import Module, VmbDali
from velbusaio.properties import SelectedProgram


class MockWriter:
    """Async no-op writer for tests."""

    async def __call__(self, data):
        """Accept and ignore outgoing messages."""


class MockController:
    """Mock controller for testing."""

    def connected(self):
        """Report connected state."""
        return True

    def _add_on_connext_callback(self, callback):
        pass

    def _remove_on_connect_callback(self, callback):
        pass

    def _add_on_disconnect_callback(self, callback):
        pass

    def _remove_on_disconnect_callback(self, callback):
        pass


def _make_dali_dimmer(
    module: VmbDali, writer: MockWriter, channel_num: int, state: int = 0
) -> Dimmer:
    """Create a DALI dimmer channel with a preset internal state."""
    dimmer = Dimmer(
        module,
        channel_num,
        f"DALI {channel_num}",
        False,
        True,
        writer,
        module.get_address(),
        slider_scale=254,
    )
    dimmer._state = state  # noqa: SLF001
    return dimmer


def _make_status_message(address: int, payload: bytes) -> DaliModuleStatusMessage:
    """Populate a DaliModuleStatusMessage from 7 payload bytes."""
    msg = DaliModuleStatusMessage()
    msg.populate(PRIORITY_LOW, address, False, payload)
    return msg


@pytest.mark.asyncio
async def test_vmbdali_loads_and_has_channels():
    """VmbDali creates placeholder channels on load."""
    module_address = 0x12
    dali_type = 69
    module = VmbDali(
        module_address,
        dali_type,
    )
    writer = MockWriter()
    await module.initialize(writer, MockController())

    await module.load()

    assert len(module._channels) > 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_registry_maps_0xee_per_module_type():
    """0xEE maps to DaliModuleStatusMessage on DALI modules and DimmerStatusMessage on VMB1DM."""
    writer = MockWriter()
    controller = MockController()

    vmbdali = VmbDali(0x10, 0x45)
    vmbdali20 = VmbDali(0x11, 0x5A)
    vmb1dm = Module(0x12, 0x07)

    await vmbdali.initialize(writer, controller)
    await vmbdali20.initialize(writer, controller)
    await vmb1dm.initialize(writer, controller)

    assert commandRegistry.get_command(0xEE, 0x45) is DaliModuleStatusMessage
    assert commandRegistry.get_command(0xEE, 0x5A) is DaliModuleStatusMessage
    assert commandRegistry.get_command(0xEE, 0x07) is DimmerStatusMessage


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", [0x45, 0x5A])
async def test_dali_module_status_preserves_channel1_on_state(module_type):
    """Channel 1 dim level is never corrupted by Part 1 or Part 2 0xEE frames."""
    writer = MockWriter()
    module = VmbDali(0x10, module_type)
    await module.initialize(writer, MockController())
    module._channels = {1: _make_dali_dimmer(module, writer, 1, state=200)}  # noqa: SLF001

    part1 = _make_status_message(
        0x10, bytes([0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00])
    )
    part2 = _make_status_message(
        0x10, bytes([0x02, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00])
    )

    await module.on_message(part1)
    assert module._channels[1]._state == 200  # noqa: SLF001

    await module.on_message(part2)
    assert module._channels[1]._state == 200  # noqa: SLF001


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", [0x45, 0x5A])
async def test_dali_module_status_part2_does_not_corrupt_channel1_when_off(module_type):
    """Channel 1 OFF stays 0 when Part 2 has non-zero A16..A23 bitmask."""
    writer = MockWriter()
    module = VmbDali(0x10, module_type)
    await module.initialize(writer, MockController())
    module._channels = {1: _make_dali_dimmer(module, writer, 1, state=0)}  # noqa: SLF001

    part2 = _make_status_message(
        0x10, bytes([0x02, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00])
    )
    await module.on_message(part2)

    assert module._channels[1]._state == 0  # noqa: SLF001


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", [0x45, 0x5A])
async def test_dali_module_status_turns_off_cleared_channels_and_preserves_on_levels(
    module_type, caplog
):
    """Cleared channels become 0, active channels keep dim levels, absent channels are ignored."""
    writer = MockWriter()
    module = VmbDali(0x10, module_type)
    await module.initialize(writer, MockController())
    module._channels = {  # noqa: SLF001
        1: _make_dali_dimmer(module, writer, 1, state=120),
        2: _make_dali_dimmer(module, writer, 2, state=150),
        17: _make_dali_dimmer(module, writer, 17, state=180),
        25: _make_dali_dimmer(module, writer, 25, state=229),
    }

    # Part 1: ch 1 ON (bit 0), ch 2 OFF (bit 1 = 0), channels 3..16 absent & OFF
    part1 = _make_status_message(
        0x10, bytes([0x01, 0x01, 0x00, 0x03, 0x00, 0xD5, 0x13])
    )
    # Part 2 (live frame): ch 25 ON (A24 = bit 0 of data[2]), ch 17 OFF, other absent channels OFF
    part2 = _make_status_message(
        0x10, bytes([0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00])
    )

    with caplog.at_level(logging.ERROR, logger="velbus-module"):
        await module.on_message(part1)
        await module.on_message(part2)

    assert module._channels[1]._state == 120  # noqa: SLF001
    assert module._channels[2]._state == 0  # noqa: SLF001
    assert module._channels[17]._state == 0  # noqa: SLF001
    assert module._channels[25]._state == 229  # noqa: SLF001
    assert set(module._channels.keys()) == {1, 2, 17, 25}  # noqa: SLF001
    assert caplog.records == []


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", [0x45, 0x5A])
async def test_dali_module_status_updates_selected_program_on_part1_only(module_type):
    """Part 1 updates selected_program if present; Part 2 does not overwrite it."""
    writer = MockWriter()
    module = VmbDali(0x10, module_type)
    await module.initialize(writer, MockController())
    module._properties["selected_program"] = SelectedProgram(  # noqa: SLF001
        module, "program", writer
    )

    part1 = _make_status_message(
        0x10, bytes([0x01, 0x00, 0x00, 0x03, 0x00, 0xD5, 0x13])
    )
    part2 = _make_status_message(
        0x10, bytes([0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00])
    )

    await module.on_message(part1)
    assert (
        module._properties["selected_program"].get_selected_program()  # noqa: SLF001
        == "summer"
    )

    await module.on_message(part2)
    assert (
        module._properties["selected_program"].get_selected_program()  # noqa: SLF001
        == "summer"
    )
