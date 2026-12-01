"""Tests for VMB4LEDPWM mode detection and DimValueStatus handling."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from velbusaio.channels.led_pwm import LedPwmRgb, LedPwmRgbw
from velbusaio.led_pwm import (
    RGB_SLOT,
    RGBW_SLOT,
    detect_led_pwm_mode,
    handle_dim_value_status,
)
from velbusaio.messages.dali_dim_value_status import DimValueStatus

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
                    "rgb": {
                        "slot": 5,
                        "busChannel": 1,
                        "components": [1, 2, 3],
                    }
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
                    }
                },
            },
        },
        "LogicalSlots": {
            "rgb": {"Type": "LedPwmRgb", "Name": "RGB"},
            "rgbw": {"Type": "LedPwmRgbw", "Name": "RGBW"},
        },
    }
}


def _module_stub(memory: dict[int, int]) -> MagicMock:
    mod = MagicMock()
    mod.get_module_spec.return_value = _LED_PWM_SPEC
    mod.get_build.return_value = "2523"
    mem = MagicMock()
    mem.cache = memory
    mod.get_memory.return_value = mem
    mod.set_led_pwm_mode(detect_led_pwm_mode(mod, memory))
    mod.get_led_pwm_items.return_value = {}
    mod.update_channel = AsyncMock()
    return mod


def test_detect_four_dimmer_mode() -> None:
    memory = {0x066C: 0, 0x06D0: 0, 0x0734: 0, 0x0798: 0}
    mod = _module_stub(memory)
    assert detect_led_pwm_mode(mod, memory) == "four_dimmer"


def test_detect_rgbw_mode() -> None:
    memory = {0x066C: 2}
    mod = _module_stub(memory)
    assert detect_led_pwm_mode(mod, memory) == "rgbw"


@pytest.mark.asyncio
async def test_dim_value_rgbw_updates_logical_channel() -> None:
    memory = {0x066C: 2}
    mod = _module_stub(memory)
    writer = AsyncMock()
    logical = LedPwmRgbw(MagicMock(), RGBW_SLOT, "RGBW", writer, 0x11, bus_channel=1)
    mod.get_led_pwm_items.return_value = {RGBW_SLOT: logical}
    mod.get_led_pwm_mode.return_value = "rgbw"

    msg = DimValueStatus()
    msg.channel = 1
    msg.dim_values = [10, 20, 30, 40]

    await handle_dim_value_status(mod, msg)
    assert logical.get_rgb() == (10, 20, 30)
    assert logical._white == 40


@pytest.mark.asyncio
async def test_dim_value_rgb_mode_channel_one() -> None:
    memory = {0x066C: 1, 0x0798: 0}
    mod = _module_stub(memory)
    writer = AsyncMock()
    logical = LedPwmRgb(MagicMock(), RGB_SLOT, "RGB", writer, 0x11, bus_channel=1)
    mod.get_led_pwm_items.return_value = {RGB_SLOT: logical}
    mod.get_led_pwm_mode.return_value = "rgb_dimmer"

    msg = DimValueStatus()
    msg.channel = 1
    msg.dim_values = [1, 2, 3]

    await handle_dim_value_status(mod, msg)
    assert logical.get_rgb() == (1, 2, 3)
    assert logical.is_on() is True
