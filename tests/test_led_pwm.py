"""Unit tests for VMB4LEDPWM mode detection and 0xA5 parsing."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from velbusaio.channels import Dimmer
from velbusaio.channels.led_pwm import LedPwmRgb, LedPwmRgbw
from velbusaio.led_pwm import (
    RGB_SLOT,
    RGBW_SLOT,
    detect_led_pwm_mode,
    handle_dim_value_status,
    merge_dim_value_rgb_update,
)
from velbusaio.messages.dim_value_status import DimValueStatus
from velbusaio.module import Module

_LED_PWM_SPEC = {
    "LedPwm": {
        "MinBuild": "2523",
        "DeviceTypeAddress": {
            "01": "066C",
            "02": "06D0",
            "03": "0734",
            "04": "0798",
        },
        "DeviceTypes": {
            "LedModule": 0,
            "RgbControl": 1,
            "RgbwControl": 2,
        },
        "Modes": {
            "four_dimmer": {
                "match": {
                    "01": "LedModule",
                    "02": "LedModule",
                    "03": "LedModule",
                    "04": "LedModule",
                },
                "expose": [1, 2, 3, 4],
            },
            "rgb_dimmer": {
                "match": {"01": "RgbControl", "04": "LedModule"},
                "expose": [4],
                "logical": {
                    "rgb": {"slot": 5, "busChannel": 1, "components": [1, 2, 3]},
                },
            },
            "rgbw": {
                "match": {"01": "RgbwControl"},
                "expose": [],
                "logical": {
                    "rgbw": {
                        "slot": 6,
                        "busChannel": 1,
                        "components": [1, 2, 3, 4],
                    },
                },
            },
        },
        "LogicalSlots": {
            "rgb": {"Type": "LedPwmRgb", "Name": "RGB"},
            "rgbw": {"Type": "LedPwmRgbw", "Name": "RGBW"},
        },
    }
}


def _module_with_led_pwm(memory: dict[int, int]) -> MagicMock:
    mod = MagicMock()
    mod.get_module_spec.return_value = _LED_PWM_SPEC
    mod.get_build.return_value = "2524"
    mem = MagicMock()
    mem.cache = memory
    mod.get_memory.return_value = mem
    return mod


class TestLedPwmModeDetection:
    def test_four_dimmer_mode(self) -> None:
        memory = {0x066C: 0, 0x06D0: 0, 0x0734: 0, 0x0798: 0}
        mod = _module_with_led_pwm(memory)
        assert detect_led_pwm_mode(mod) == "four_dimmer"

    def test_rgb_dimmer_mode(self) -> None:
        memory = {0x066C: 1, 0x0798: 0}
        mod = _module_with_led_pwm(memory)
        assert detect_led_pwm_mode(mod) == "rgb_dimmer"

    def test_rgbw_mode(self) -> None:
        memory = {0x066C: 2}
        mod = _module_with_led_pwm(memory)
        assert detect_led_pwm_mode(mod) == "rgbw"

    def test_old_build_forces_four_dimmer(self) -> None:
        memory = {0x066C: 2}
        mod = _module_with_led_pwm(memory)
        mod.get_build.return_value = "2510"
        assert detect_led_pwm_mode(mod) == "four_dimmer"


class TestMergeRgbUpdate:
    def test_no_change_byte(self) -> None:
        channel = MagicMock()
        channel._red = 10
        channel._green = 20
        channel._blue = 30
        channel._white = 5
        out = merge_dim_value_rgb_update(
            channel, red=255, green=40, blue=255, white=255
        )
        assert out["red"] == 10
        assert out["green"] == 40
        assert out["blue"] == 30
        assert out["white"] == 5


@pytest.mark.asyncio
class TestDimValueStatusParsing:
    async def test_rgbw_packet(self) -> None:
        mod = MagicMock()
        mod.get_led_pwm_mode.return_value = "rgbw"
        writer = AsyncMock()
        item = LedPwmRgbw(MagicMock(), RGBW_SLOT, "RGBW", writer, 0x11, bus_channel=1)
        mod.get_led_pwm_items.return_value = {RGBW_SLOT: item}

        msg = DimValueStatus()
        msg.channel = 1
        msg.dim_values = [100, 50, 25, 10]

        await handle_dim_value_status(mod, msg)
        assert item.get_rgb() == (100, 50, 25)
        assert item._white == 10
        assert item.is_on() is True

    async def test_rgb_packet(self) -> None:
        mod = MagicMock()
        mod.get_led_pwm_mode.return_value = "rgb_dimmer"
        mod.update_channel = AsyncMock()
        writer = AsyncMock()
        item = LedPwmRgb(MagicMock(), RGB_SLOT, "RGB", writer, 0x11, bus_channel=1)
        mod.get_led_pwm_items.return_value = {RGB_SLOT: item}

        msg = DimValueStatus()
        msg.channel = 1
        msg.dim_values = [10, 20, 30]

        await handle_dim_value_status(mod, msg)
        assert item.get_rgb() == (10, 20, 30)
        assert item.is_on() is True

    async def test_four_dimmer_ignores_no_change(self) -> None:
        mod = MagicMock()
        mod.get_led_pwm_mode.return_value = "four_dimmer"
        mod.get_led_pwm_items.return_value = {}
        mod.update_channel = AsyncMock()

        msg = DimValueStatus()
        msg.channel = 1
        msg.dim_values = [50, 255, 0, 255]

        await handle_dim_value_status(mod, msg)
        assert mod.update_channel.await_count == 2
        mod.update_channel.assert_any_await(1, {"state": 50})
        mod.update_channel.assert_any_await(3, {"state": 0})

    async def test_rgb_dimmer_single_channel_ignores_no_change(self) -> None:
        mod = MagicMock()
        mod.get_led_pwm_mode.return_value = "rgb_dimmer"
        mod.get_led_pwm_items.return_value = {}
        mod.update_channel = AsyncMock()

        no_change_msg = DimValueStatus()
        no_change_msg.channel = 4
        no_change_msg.dim_values = [255]
        await handle_dim_value_status(mod, no_change_msg)
        mod.update_channel.assert_not_awaited()

        valid_msg = DimValueStatus()
        valid_msg.channel = 4
        valid_msg.dim_values = [120]
        await handle_dim_value_status(mod, valid_msg)
        mod.update_channel.assert_awaited_once_with(4, {"state": 120})


@pytest.mark.asyncio
async def test_vmb4ledpwm_dimmer_channels_use_logarithmic_curve(tmp_path) -> None:
    """VMB4LEDPWM-20 physical Dimmer channels use logarithmic 0..254 scaling on raw bus."""
    writer = AsyncMock()
    controller = MagicMock()
    controller.manager_backend = None
    module = Module.factory(
        module_address=0x11,
        module_type=0x06,
        cache_dir=str(tmp_path),
    )
    await module.initialize(writer, controller)
    await module._load_default_channels()

    for ch_num in range(1, 5):
        dimmer = module.get_channels()[ch_num]
        assert isinstance(dimmer, Dimmer)
        assert dimmer.slider_scale == 254
        assert dimmer.logarithmic is True

    ch1 = module.get_channels()[1]
    assert isinstance(ch1, Dimmer)
    await ch1.update({"state": 203})
    assert ch1.get_dimmer_state() == 25

    await ch1.set_dimmer_state(50)
    sent_msg = writer.await_args_list[-1].args[0]
    assert sent_msg.dimmer_state == 229


@pytest.mark.asyncio
async def test_vmb4ledpwm_dimmer_channels_under_signum_manager(tmp_path) -> None:
    """VMB4LEDPWM-20 Dimmer channels bypass logarithmic scaling when using Signum Manager."""
    writer = AsyncMock()
    backend = MagicMock()
    backend.apply_command_effect = AsyncMock()
    controller = MagicMock()
    controller.manager_backend = backend
    module = Module.factory(
        module_address=0x11,
        module_type=0x06,
        cache_dir=str(tmp_path),
    )
    await module.initialize(writer, controller)
    await module._load_default_channels()

    ch1 = module.get_channels()[1]
    assert isinstance(ch1, Dimmer)
    assert ch1.logarithmic is True

    await ch1.update({"state": 50})
    assert ch1.get_dimmer_state() == 50

    await ch1.set_dimmer_state(75)
    writer.assert_not_called()
    effect = backend.apply_command_effect.await_args.args[1]
    assert effect.channel == 1
    assert effect.level == 75
    assert effect.is_percent is True


@pytest.mark.asyncio
@pytest.mark.parametrize("module_type", [0x24, 0x4B])
async def test_dc_20_dimmer_channels_remain_linear(tmp_path, module_type: int) -> None:
    """VMB2DC-20 (0x24) and VMB8DC-20 (0x4B) stay linear 0..254."""
    writer = AsyncMock()
    controller = MagicMock()
    controller.manager_backend = None
    module = Module.factory(
        module_address=0x12,
        module_type=module_type,
        cache_dir=str(tmp_path),
    )
    await module.initialize(writer, controller)
    await module._load_default_channels()

    ch1 = module.get_channels()[1]
    assert isinstance(ch1, Dimmer)
    assert ch1.slider_scale == 254
    assert ch1.logarithmic is False
