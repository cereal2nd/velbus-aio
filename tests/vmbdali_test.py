import pytest

from velbusaio.channels import Dimmer
from velbusaio.messages.dali_dim_value_status import DimValueStatus
from velbusaio.module import VmbDali


class MockWriter:
    async def __call__(self, data):
        pass


class MockController:
    """Mock controller for testing."""

    def connected(self):
        return True

    def _add_on_connext_callback(self, callback):
        pass

    def _remove_on_connect_callback(self, callback):
        pass

    def _add_on_disconnect_callback(self, callback):
        pass

    def _remove_on_disconnect_callback(self, callback):
        pass


@pytest.mark.asyncio
async def test_vmbdali_loads_and_has_channels():
    module_address = 0x12
    dali_type = 69
    module = VmbDali(
        module_address,
        dali_type,
    )
    writer = MockWriter()
    await module.initialize(writer, MockController())

    await module.load()

    assert len(module._channels) > 0


async def _make_vmbdali_with_dimmers(
    channel_nums: list[int],
    initial_state: int = 0,
    group_members: dict[int, set[int]] | None = None,
) -> VmbDali:
    """Create an initialized VmbDali module populated with Dimmer channels."""
    module_address = 0x12
    dali_type = 0x45
    module = VmbDali(module_address, dali_type)
    writer = MockWriter()
    await module.initialize(writer, MockController())

    channels = module.get_channels()
    for num in channel_nums:
        dimmer = Dimmer(
            module,
            num,
            f"DALI {num}",
            False,
            True,
            writer,
            module_address,
            slider_scale=254,
        )
        await dimmer.update({"state": initial_state})
        channels[num] = dimmer

    if group_members is not None:
        module.group_members = group_members

    return module


def _channel_state(module: VmbDali, channel_num: int) -> int:
    """Return the raw integer state stored on a dimmer channel."""
    state: int = module.get_channels()[channel_num].get_channel_info()["state"]
    return state


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_broadcast() -> None:
    """Explicit broadcast (channel 81) updates all channels."""
    module = await _make_vmbdali_with_dimmers([1, 2, 3], initial_state=10)

    msg = DimValueStatus(address=0x12)
    msg.channel = 81
    msg.dim_values = [128]
    await module.on_message(msg)

    assert _channel_state(module, 1) == 128
    assert _channel_state(module, 2) == 128
    assert _channel_state(module, 3) == 128


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_broadcast_ignores_trailing_bytes() -> None:
    """Broadcast with trailing bytes applies channel 81 and ignores channel 82+."""
    module = await _make_vmbdali_with_dimmers([1, 2, 3], initial_state=10)

    msg = DimValueStatus(address=0x12)
    msg.channel = 81
    msg.dim_values = [128, 0]
    await module.on_message(msg)

    assert _channel_state(module, 1) == 128
    assert _channel_state(module, 2) == 128
    assert _channel_state(module, 3) == 128


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_group_spillover_does_not_broadcast() -> None:
    """Group packet spilling past channel 80 updates valid groups without broadcasting."""
    module = await _make_vmbdali_with_dimmers(
        [1, 2, 3, 4],
        initial_state=42,
        group_members={13: {1}, 14: {2}, 15: {3}},
    )

    msg = DimValueStatus(address=0x12)
    msg.channel = 78
    msg.dim_values = [10, 20, 30, 200, 100]
    await module.on_message(msg)

    assert _channel_state(module, 1) == 10
    assert _channel_state(module, 2) == 20
    assert _channel_state(module, 3) == 30
    assert _channel_state(module, 4) == 42


@pytest.mark.asyncio
async def test_vmbdali_dim_value_status_out_of_range_channel_ignored() -> None:
    """Out-of-range start channels (e.g. 0 or 82) do not modify any channel."""
    module = await _make_vmbdali_with_dimmers([1, 2, 3], initial_state=42)

    msg_high = DimValueStatus(address=0x12)
    msg_high.channel = 82
    msg_high.dim_values = [200]
    await module.on_message(msg_high)

    msg_zero = DimValueStatus(address=0x12)
    msg_zero.channel = 0
    msg_zero.dim_values = [200, 150]
    await module.on_message(msg_zero)

    assert _channel_state(module, 1) == 42
    assert _channel_state(module, 2) == 42
    assert _channel_state(module, 3) == 42
