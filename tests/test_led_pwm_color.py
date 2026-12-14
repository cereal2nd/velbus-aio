"""Colour reference and brightness helpers for LED PWM channels."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from velbusaio.channels.led_pwm import (
    LedPwmRgbw,
    scale_color_components,
)
from velbusaio.command_effects import SetLedPwmColor


def _pwm_module() -> MagicMock:
    """Module stub that routes colour commands through Signum manager effects."""
    module = MagicMock()
    module.manager_transport_active.return_value = True
    module.apply_manager_command_effect = AsyncMock()
    module.get_address.return_value = 0x11
    return module


@pytest.mark.parametrize(
    ("components", "old_brightness", "new_brightness", "expected"),
    [
        ((50, 0, 0), 50, 100, (100, 0, 0)),
        ((10, 20, 30, 40), 40, 60, (15, 30, 45, 60)),
    ],
)
def test_scale_color_components(
    components: tuple[int, ...],
    old_brightness: int,
    new_brightness: int,
    expected: tuple[int, ...],
) -> None:
    assert (
        scale_color_components(components, old_brightness, new_brightness) == expected
    )


def test_rgbw_get_brightness_includes_white() -> None:
    channel = LedPwmRgbw(
        MagicMock(), 6, "RGBW", AsyncMock(), 0x11, bus_channel=1
    )
    channel._red, channel._green, channel._blue, channel._white = 10, 20, 30, 40
    channel._is_on = True
    assert channel.get_brightness() == 40


@pytest.mark.asyncio
async def test_set_brightness_only_uses_reference() -> None:
    channel = LedPwmRgbw(
        _pwm_module(), 6, "RGBW", AsyncMock(), 0x11, bus_channel=1
    )
    channel.remember_color(255, 128, 64, 128, reference_brightness=255)
    await channel.set_brightness_only(1)
    channel.remember_color(255, 128, 64, 128, reference_brightness=255)
    await channel.set_brightness_only(255)
    effect = channel._module.apply_manager_command_effect.await_args_list[-1].args[1]
    assert isinstance(effect, SetLedPwmColor)
    payload = effect.payload
    assert int(payload["Red"]) > 200
    assert int(payload["Green"]) > 100


@pytest.mark.asyncio
async def test_set_brightness_only_default_when_all_zero() -> None:
    channel = LedPwmRgbw(
        _pwm_module(), 6, "RGBW", AsyncMock(), 0x11, bus_channel=1
    )
    await channel.set_brightness_only(128)
    effect = channel._module.apply_manager_command_effect.await_args.args[1]
    assert isinstance(effect, SetLedPwmColor)
    assert int(effect.payload["Red"]) == pytest.approx(128, abs=2)
