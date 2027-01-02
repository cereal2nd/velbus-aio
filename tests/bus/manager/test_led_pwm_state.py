"""Colour state of a VMB4LEDPWM-20 through Signum Manager."""

from __future__ import annotations

from house import channel, module
import pytest

from velbusaio.channels import LedPwmRgbw


@pytest.mark.asyncio
async def test_rgbw_state(start_house) -> None:
    """The Manager sends the colour with lower case keys."""
    strip = channel(
        "STRIP",
        1,
        "RGBW",
        "Kitchen strip",
        {
            "LedPwmColor": {
                "red": 10,
                "green": 20,
                "blue": 30,
                "white": 40,
                "brightness": 40,
            }
        },
    )
    house = await start_house(module("VMB4LEDPWM_20", [strip]))
    (light,) = house.module.get_led_pwm_items().values()
    assert isinstance(light, LedPwmRgbw)

    assert light.get_name() == "Kitchen strip"
    assert light.get_rgbw() == (10, 20, 30, 40)
    assert light.is_on() is True

    off = dict.fromkeys(("red", "green", "blue", "white", "brightness"), 0)
    await house.report("STRIP", LedPwmColor=off)
    assert light.get_rgbw() == (0, 0, 0, 0)
    assert light.is_on() is False
