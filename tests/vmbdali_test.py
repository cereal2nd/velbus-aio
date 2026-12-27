"""Tests for VmbDali module loading and DALI message handling."""

import json
import logging
import pathlib
from unittest.mock import AsyncMock

import pytest

import velbusaio.bus  # noqa: F401  # avoid pre-existing channels/module import cycle when run standalone
from velbusaio.channels import Channel, Dimmer
from velbusaio.command_registry import commandRegistry
from velbusaio.const import NO_RTR, PRIORITY_LOW
from velbusaio.messages.channel_name_request import (
    COMMAND_CODE as CHANNEL_NAME_REQUEST_COMMAND_CODE,
)
from velbusaio.messages.dali_device_settings import (
    DaliDeviceSetting,
    DaliDeviceSettingMsg,
    DeviceType,
)
from velbusaio.messages.dali_module_status import DaliModuleStatusMessage
from velbusaio.messages.dim_value_status import DimValueStatus
from velbusaio.messages.dimmer_status import DimmerStatusMessage
from velbusaio.module import Module, VmbDali
from velbusaio.properties import SelectedProgram

DALI_ADDRESS = 0x12
DALI_TYPE = 0x45


class MockWriter:
    """Mock async message writer that records sent messages."""

    def __init__(self):
        """Initialize recorded message list."""
        self.sent = []

    async def __call__(self, data):
        """Record an outgoing message."""
        self.sent.append(data)


class MockController:
    """Mock controller for testing."""

    def connected(self):
        """Return connected status."""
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


def _device_type_msg(
    channel: int, device_type: DeviceType, address: int = DALI_ADDRESS
) -> DaliDeviceSettingMsg:
    msg = DaliDeviceSettingMsg()
    msg.populate(
        PRIORITY_LOW,
        address,
        False,
        bytes([channel, DaliDeviceSetting.DeviceType.value, device_type.value]),
    )
    return msg


def _dim_value_status_msg(
    channel: int, values: list[int], address: int = DALI_ADDRESS
) -> DimValueStatus:
    msg = DimValueStatus()
    msg.populate(PRIORITY_LOW, address, False, bytes([channel, *values]))
    return msg


async def _init_dali(
    cache_dir: pathlib.Path | None = None,
    cache_payload: dict | None = None,
) -> tuple[VmbDali, MockWriter]:
    if cache_dir is not None and cache_payload is not None:
        (cache_dir / f"{DALI_ADDRESS}.json").write_text(json.dumps(cache_payload))
    module = VmbDali(
        DALI_ADDRESS,
        DALI_TYPE,
        cache_dir=str(cache_dir) if cache_dir is not None else None,
    )
    writer = MockWriter()
    await module.initialize(writer, MockController())
    await module.load()
    writer.sent.clear()
    return module, writer


async def _make_vmbdali_with_dimmers(
    channel_states: dict[int, int],
    *,
    module_address: int = 0x10,
    module_type: int = 0x5A,
) -> tuple[VmbDali, dict[int, AsyncMock]]:
    module = VmbDali(module_address, module_type)
    writer = MockWriter()
    await module.initialize(writer, MockController())

    callbacks: dict[int, AsyncMock] = {}
    for ch_num, initial_state in channel_states.items():
        dimmer = Dimmer(
            module,
            ch_num,
            f"DALI {ch_num}",
            False,
            True,
            writer,
            module_address,
            slider_scale=254,
            logarithmic=True,
        )
        dimmer._state = initial_state
        cb = AsyncMock()
        dimmer.on_status_update(cb)
        module._channels[ch_num] = dimmer
        callbacks[ch_num] = cb
    return module, callbacks


def _decode_dimmer_status(address: int, frame: list[int]) -> DimmerStatusMessage:
    """Populate a DimmerStatusMessage from a raw 0xEE command frame."""
    assert frame[0] == 0xEE
    msg = DimmerStatusMessage(address)
    msg.populate(PRIORITY_LOW, address, False, bytes(frame[1:]))
    return msg


async def _make_vmbdali_with_dimmer_ch1(
    dali_type: int, initial_state: int
) -> tuple[VmbDali, Dimmer]:
    """Create a VmbDali module with a configured Dimmer on channel 1."""
    module_address = 0x12
    writer = MockWriter()
    module = VmbDali(module_address, dali_type)
    await module.initialize(writer, MockController())
    await module.load()

    dev_type_msg = DaliDeviceSettingMsg(module_address)
    dev_type_msg.populate(
        PRIORITY_LOW,
        module_address,
        False,
        bytes([1, DaliDeviceSetting.DeviceType.value, DeviceType.LedModule.value]),
    )
    await module.on_message(dev_type_msg)

    ch1 = module.get_channels()[1]
    assert isinstance(ch1, Dimmer)
    await ch1.update({"state": initial_state})
    return module, ch1


@pytest.mark.asyncio
async def test_vmbdali_loads_and_has_channels():
    """VmbDali loads placeholder channels."""
    module_address = 0x12
    dali_type = 69
    module = VmbDali(
        module_address,
        dali_type,
    )
    writer = MockWriter()
    await module.initialize(writer, MockController())

    await module.load()

    assert len(module.get_channels()) > 0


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


@pytest.mark.asyncio
async def test_vmbdali_cached_dimmer_preserved_on_subsequent_device_type_msg(tmp_path):
    """Subsequent 0xE8 messages must not overwrite an existing cached Dimmer."""
    cache = {
        "name": "DALI",
        "channels": {
            "1": {"name": "Kitchen Spot", "type": "Dimmer", "subdevice": True},
        },
        "sub_addresses": {},
        "properties": {},
    }
    module, writer = await _init_dali(cache_dir=tmp_path, cache_payload=cache)

    # Initial 0xE8 promotes placeholder Channel -> cached Dimmer.
    await module.on_message(_device_type_msg(1, DeviceType.LedModule))
    dimmer = module.get_channels()[1]
    assert isinstance(dimmer, Dimmer)
    assert dimmer.get_name() == "Kitchen Spot"
    assert dimmer.is_loaded() is True
    assert writer.sent == []

    # Consumer (e.g. Home Assistant entity) subscribes and receives an initial level.
    callback_levels: list[int] = []

    async def on_update() -> None:
        callback_levels.append(dimmer.get_dimmer_state())

    dimmer.on_status_update(on_update)
    await module.on_message(_dim_value_status_msg(1, [203]))
    assert dimmer.is_on() is True
    assert dimmer.get_dimmer_state() == 25
    assert callback_levels == [25]

    # Another 0xE8 arrives later (e.g. VelbusLink scan / another client querying 0xE7).
    await module.on_message(_device_type_msg(1, DeviceType.LedModule))

    assert module.get_channels()[1] is dimmer
    assert dimmer.get_dimmer_state() == 25
    assert dimmer.get_name() == "Kitchen Spot"
    assert writer.sent == []

    # Subsequent DimValueStatus must still invoke the registered callback.
    await module.on_message(_dim_value_status_msg(1, [254]))
    assert dimmer.get_dimmer_state() == 100
    assert callback_levels == [25, 100]


@pytest.mark.asyncio
async def test_vmbdali_uncached_dimmer_preserved_on_subsequent_device_type_msg(
    tmp_path,
):
    """Subsequent 0xE8 messages must not replace an existing uncached Dimmer or re-request its name."""
    module, writer = await _init_dali(cache_dir=tmp_path)

    # First 0xE8 creates a Dimmer and requests its channel name.
    await module.on_message(_device_type_msg(2, DeviceType.LedModule))
    dimmer = module.get_channels()[2]
    assert isinstance(dimmer, Dimmer)
    assert any(
        getattr(msg, "_command_code", None) == CHANNEL_NAME_REQUEST_COMMAND_CODE
        for msg in writer.sent
    )
    writer.sent.clear()

    callback_levels: list[int] = []

    async def on_update() -> None:
        callback_levels.append(dimmer.get_dimmer_state())

    dimmer.on_status_update(on_update)
    await module.on_message(_dim_value_status_msg(2, [203]))
    assert dimmer.get_dimmer_state() == 25
    assert callback_levels == [25]

    # Second 0xE8 must keep the exact same Dimmer and send no extra name request.
    await module.on_message(_device_type_msg(2, DeviceType.Dimmer))

    assert module.get_channels()[2] is dimmer
    assert dimmer.get_dimmer_state() == 25
    assert writer.sent == []

    await module.on_message(_dim_value_status_msg(2, [254]))
    assert dimmer.get_dimmer_state() == 100
    assert callback_levels == [25, 100]


@pytest.mark.asyncio
async def test_vmbdali_initial_load_with_cached_dimmer_replaces_placeholder_and_missing(
    tmp_path,
):
    """Initial 0xE8 with cached Dimmer metadata creates a Dimmer with the cached name."""
    cache = {
        "name": "DALI",
        "channels": {
            "3": {"name": "Living Room", "type": "Dimmer", "subdevice": True},
            "4": {"name": "Hallway", "type": "Dimmer", "subdevice": True},
        },
        "sub_addresses": {},
        "properties": {},
    }
    module, writer = await _init_dali(cache_dir=tmp_path, cache_payload=cache)

    # Channel 3 is a placeholder Channel; channel 4 is missing from _channels.
    channels = module.get_channels()
    assert type(channels[3]) is Channel
    del channels[4]

    await module.on_message(_device_type_msg(3, DeviceType.LedModule))
    await module.on_message(_device_type_msg(4, DeviceType.LedModule))

    for chan_num, expected_name in ((3, "Living Room"), (4, "Hallway")):
        dimmer = module.get_channels()[chan_num]
        assert isinstance(dimmer, Dimmer)
        assert dimmer.get_name() == expected_name
        assert dimmer.is_loaded() is True
        assert dimmer.slider_scale == 254
        assert dimmer.logarithmic is True

    assert writer.sent == []


@pytest.mark.asyncio
async def test_vmbdali_no_device_present_removes_channel(tmp_path):
    """DaliDeviceType.NoDevicePresent removes placeholder or existing Dimmer channels."""
    cache = {
        "name": "DALI",
        "channels": {
            "5": {"name": "Desk Lamp", "type": "Dimmer", "subdevice": True},
        },
        "sub_addresses": {},
        "properties": {},
    }
    module, _writer = await _init_dali(cache_dir=tmp_path, cache_payload=cache)

    # Remove a placeholder Channel
    assert 6 in module.get_channels()
    await module.on_message(_device_type_msg(6, DeviceType.NoDevicePresent))
    assert 6 not in module.get_channels()

    # Removing an already absent channel is a safe no-op
    await module.on_message(_device_type_msg(6, DeviceType.NoDevicePresent))
    assert 6 not in module.get_channels()

    # Promote channel 5 to Dimmer, then remove it via NoDevicePresent
    await module.on_message(_device_type_msg(5, DeviceType.LedModule))
    assert isinstance(module.get_channels()[5], Dimmer)
    await module.on_message(_device_type_msg(5, DeviceType.NoDevicePresent))
    assert 5 not in module.get_channels()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_ignores_no_change_single_channel():
    """DimValueStatus 0xFF (255) leaves single DALI channels unchanged."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 100, 2: 0, 3: 50})

    msg = DimValueStatus(0x10)
    msg.populate(
        PRIORITY_LOW,
        0x10,
        NO_RTR,
        bytes([0x01, DimValueStatus.NO_CHANGE, DimValueStatus.NO_CHANGE, 200]),
    )
    await module.on_message(msg)

    assert module._channels[1]._state == 100
    assert module._channels[2]._state == 0
    assert module._channels[2].is_on() is False
    assert module._channels[3]._state == 200
    callbacks[1].assert_not_awaited()
    callbacks[2].assert_not_awaited()
    callbacks[3].assert_awaited_once()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_captured_group_frame_ignores_no_change():
    """Replay live VMBDALI-20 frame [0xA5, 0x4D, 0x00, 0xFF, 0xFF, 0xFE].

    Group 12 (ch 77) turns OFF (0), Groups 13 (ch 78) and 14 (ch 79) have
    0xFF (unchanged) and must not flip OFF members to phantom ON or clobber
    channels shared with Group 12, and Group 15 (ch 80) turns ON (254).
    """
    initial_states = {
        1: 0,
        6: 0,
        10: 0,
        14: 0,
        22: 0,
        23: 0,
        24: 0,
        29: 128,
        30: 128,
    }
    module, callbacks = await _make_vmbdali_with_dimmers(initial_states)
    module.group_members = {
        12: {29, 30},
        13: {22, 23, 24, 29, 30},
        14: {10, 14},
        15: {1, 6},
    }

    msg = DimValueStatus(0x10)
    msg.populate(
        PRIORITY_LOW,
        0x10,
        NO_RTR,
        bytes([0x4D, 0x00, 0xFF, 0xFF, 0xFE]),
    )
    assert msg.channel == 77
    assert msg.dim_values == [0, 255, 255, 254]

    await module.on_message(msg)

    # Group 12 -> 0 (and not overwritten by Group 13's 0xFF)
    for ch in (29, 30):
        assert module._channels[ch]._state == 0
        assert module._channels[ch].is_on() is False
        callbacks[ch].assert_awaited_once()

    # Groups 13 (non-Group-12 members) and 14 -> unchanged (stay OFF)
    for ch in (22, 23, 24, 10, 14):
        assert module._channels[ch]._state == 0
        assert module._channels[ch].is_on() is False
        callbacks[ch].assert_not_awaited()

    # Group 15 -> 254 (full ON)
    for ch in (1, 6):
        assert module._channels[ch]._state == 254
        assert module._channels[ch].is_on() is True
        assert module._channels[ch].get_dimmer_state() == 100
        callbacks[ch].assert_awaited_once()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_broadcast_ignores_no_change():
    """Broadcast channel 81 ignores 0xFF (255) and applies valid values."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 0, 2: 100})

    no_change_msg = DimValueStatus(0x10)
    no_change_msg.populate(
        PRIORITY_LOW, 0x10, NO_RTR, bytes([81, DimValueStatus.NO_CHANGE])
    )
    await module.on_message(no_change_msg)

    assert module._channels[1]._state == 0
    assert module._channels[2]._state == 100
    callbacks[1].assert_not_awaited()
    callbacks[2].assert_not_awaited()

    valid_msg = DimValueStatus(0x10)
    valid_msg.populate(PRIORITY_LOW, 0x10, NO_RTR, bytes([81, 127]))
    await module.on_message(valid_msg)

    assert module._channels[1]._state == 127
    assert module._channels[2]._state == 127
    callbacks[1].assert_awaited_once()
    callbacks[2].assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("dali_type", [0x45, 0x5A])
async def test_vmbdali_ignores_0xee_dimmer_status_when_channel1_on(dali_type: int):
    """0xEE Part 1 and Part 2 frames must not overwrite an ON channel 1."""
    module, ch1 = await _make_vmbdali_with_dimmer_ch1(dali_type, initial_state=200)

    callbacks = 0

    async def on_update() -> None:
        nonlocal callbacks
        callbacks += 1

    ch1.on_status_update(on_update)

    part1 = _decode_dimmer_status(
        module.get_address(), [0xEE, 0x01, 0x00, 0x00, 0x03, 0x00, 0xD5, 0x13]
    )
    part2 = _decode_dimmer_status(
        module.get_address(), [0xEE, 0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00]
    )

    await module.on_message(part1)
    await module.on_message(part2)

    assert ch1.get_channel_info()["state"] == 200
    assert ch1.get_dimmer_state() == 23
    assert ch1.is_on() is True
    assert callbacks == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("dali_type", [0x45, 0x5A])
async def test_vmbdali_ignores_0xee_part2_nonzero_bitmask_when_channel1_off(
    dali_type: int,
):
    """0xEE Part 2 with non-zero A16..A23 bitmask must not turn OFF channel 1 ON."""
    module, ch1 = await _make_vmbdali_with_dimmer_ch1(dali_type, initial_state=0)

    callbacks = 0

    async def on_update() -> None:
        nonlocal callbacks
        callbacks += 1

    ch1.on_status_update(on_update)

    part2 = _decode_dimmer_status(
        module.get_address(), [0xEE, 0x02, 0x05, 0x00, 0x00, 0x00, 0x00, 0x00]
    )

    await module.on_message(part2)

    assert ch1.get_channel_info().get("state", 0) == 0
    assert ch1.get_dimmer_state() == 0
    assert ch1.is_on() is False
    assert callbacks == 0


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_broadcast() -> None:
    """Explicit broadcast (channel 81) updates all channels."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 10, 2: 10, 3: 10})

    await module.on_message(_dim_value_status_msg(81, [128], address=0x10))

    for ch in (1, 2, 3):
        assert module.get_channels()[ch].get_channel_info()["state"] == 128
        callbacks[ch].assert_awaited_once()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_broadcast_ignores_trailing_bytes() -> None:
    """Broadcast with trailing bytes applies channel 81 and ignores channel 82+."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 10, 2: 10, 3: 10})

    await module.on_message(_dim_value_status_msg(81, [128, 0], address=0x10))

    for ch in (1, 2, 3):
        assert module.get_channels()[ch].get_channel_info()["state"] == 128
        callbacks[ch].assert_awaited_once()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_group_spillover_does_not_broadcast() -> None:
    """Group packet spilling past channel 80 updates valid groups without broadcasting."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 42, 2: 42, 3: 42, 4: 42})
    module.group_members = {13: {1}, 14: {2}, 15: {3}}

    await module.on_message(
        _dim_value_status_msg(78, [10, 20, 30, 200, 100], address=0x10)
    )

    assert module.get_channels()[1].get_channel_info()["state"] == 10
    assert module.get_channels()[2].get_channel_info()["state"] == 20
    assert module.get_channels()[3].get_channel_info()["state"] == 30
    assert module.get_channels()[4].get_channel_info()["state"] == 42
    callbacks[1].assert_awaited_once()
    callbacks[2].assert_awaited_once()
    callbacks[3].assert_awaited_once()
    callbacks[4].assert_not_awaited()


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_out_of_range_channel_ignored() -> None:
    """Out-of-range start channels (e.g. 0 or 82) do not modify any channel."""
    module, callbacks = await _make_vmbdali_with_dimmers({1: 42, 2: 42, 3: 42})

    await module.on_message(_dim_value_status_msg(82, [200], address=0x10))
    await module.on_message(_dim_value_status_msg(0, [200, 150], address=0x10))

    for ch in (1, 2, 3):
        assert module.get_channels()[ch].get_channel_info()["state"] == 42
        callbacks[ch].assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("dali_type", [0x45, 0x5A])
async def test_vmbdali_dimmer_uses_logarithmic_curve(dali_type: int) -> None:
    """VmbDali channels map raw DALI levels using the IEC 62386-102 logarithmic curve."""
    module, ch1 = await _make_vmbdali_with_dimmer_ch1(dali_type, initial_state=0)
    assert ch1.slider_scale == 254
    assert ch1.logarithmic is True

    # Incoming DimValueStatus raw values match VMBDALI protocol table percentages.
    for raw, expected_pct in ((0, 0), (1, 1), (85, 1), (97, 1), (203, 25), (229, 51), (243, 74), (254, 100)):
        await module.on_message(_dim_value_status_msg(1, [raw], address=module.get_address()))
        assert ch1.get_dimmer_state() == expected_pct

    # Outgoing set_dimmer_state encodes percentage back to DALI arc power level.
    writer = module._writer
    assert isinstance(writer, MockWriter)
    writer.sent.clear()
    await ch1.set_dimmer_state(1)
    await ch1.set_dimmer_state(25)
    await ch1.set_dimmer_state(50)
    await ch1.set_dimmer_state(75)
    await ch1.set_dimmer_state(100)
    assert [msg.dimmer_state for msg in writer.sent] == [85, 203, 229, 243, 254]

    
@pytest.mark.asyncio
async def test_vmbdali_device_present_creates_dimmer():
    """Device type 127 (device present) turns a placeholder into a Dimmer."""
    module, _writer = await _init_dali()

    await module.on_message(_device_type_msg(1, DeviceType.DevicePresent))

    assert isinstance(module.get_channels()[1], Dimmer)


@pytest.mark.asyncio
async def test_vmbdali_address_conflict_keeps_dimmer_and_warns(caplog):
    """An address conflict is exposed as a Dimmer and logged, also on repeats."""
    module, _writer = await _init_dali()

    await module.on_message(_device_type_msg(3, DeviceType.AddressConflict))
    dimmer = module.get_channels()[3]
    assert isinstance(dimmer, Dimmer)
    assert "DALI address conflict" in caplog.text
    assert "(DALI address A2)" in caplog.text

    caplog.clear()
    await module.on_message(_device_type_msg(3, DeviceType.AddressConflict))
    assert module.get_channels()[3] is dimmer
    assert "DALI address conflict" in caplog.text
