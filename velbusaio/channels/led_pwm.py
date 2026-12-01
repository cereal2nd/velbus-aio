"""VMB4LEDPWM-20 logical RGB and RGBW channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, cast

from velbusaio.channels._command import _command_message
from velbusaio.channels.base import Channel
from velbusaio.command_effects import SetLedPwmColor
from velbusaio.message import Message
from velbusaio.messages.set_color import SetColorMessage

if TYPE_CHECKING:
    from velbusaio.module import Module

_NO_CHANGE = 255


def _clamp_bus(value: int) -> int:
    """Map 0-255 inputs to bus 0-254; 255 means no change on RX only."""
    if value >= 255:
        return 254
    return max(0, min(254, int(value)))


class LedPwmColorBase(Channel):
    """Shared colour state for logical LED PWM channels."""

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        address: int,
        *,
        bus_channel: int,
    ) -> None:
        """Initialize a logical LED PWM colour channel."""
        super().__init__(
            module,
            num,
            name,
            nameEditable=False,
            subDevice=True,
            writer=writer,
            address=address,
        )
        self._bus_channel = bus_channel
        self._red = 0
        self._green = 0
        self._blue = 0
        self._white = 0
        self._is_on = False

    def get_categories(self) -> list[str]:
        """Return Home Assistant platform categories."""
        return ["led_pwm_light"]

    def get_sensor_types(self) -> list[str]:
        """Return integrator sensor keys (none for LED PWM)."""
        return []

    def is_on(self) -> bool:
        """Return whether any colour component is active."""
        return self._is_on

    def get_rgb(self) -> tuple[int, int, int]:
        """Return RGB on the bus 0-254 scale."""
        return (self._red, self._green, self._blue)

    def get_brightness(self) -> int:
        """Return brightness as the max RGB component."""
        return max(self._red, self._green, self._blue)

    async def set_color(
        self,
        red: int,
        green: int,
        blue: int,
        *,
        brightness: int,
        white: int = 0,
    ) -> None:
        """Set colour and brightness on the bus or via Signum."""
        bus_r = _clamp_bus(red)
        bus_g = _clamp_bus(green)
        bus_b = _clamp_bus(blue)
        bus_w = _clamp_bus(white)
        bus_brightness = _clamp_bus(brightness)

        if self._module.manager_transport_active():
            payload: dict[str, object] = {
                "Red": bus_r,
                "Green": bus_g,
                "Blue": bus_b,
                "Brightness": bus_brightness,
            }
            if isinstance(self, LedPwmRgbw):
                payload["White"] = bus_w
            await self._module.apply_manager_command_effect(
                self.get_module_address(),
                SetLedPwmColor(channel=self._num, payload=payload),
            )
            return

        msg = cast(
            "SetColorMessage",
            _command_message(0x1E, self._module, self._address),
        )
        msg.color_channel = self._bus_channel
        msg.color_brightness = bus_brightness
        msg.red = bus_r
        msg.green = bus_g
        msg.blue = bus_b
        msg.white = bus_w
        await self._writer(msg)

    async def apply_color_state(self, data: dict[str, object]) -> None:
        """Apply RGB(W) state from bus or Signum (0xA5 / LedPwmColor)."""
        if "red" in data and isinstance(data["red"], int):
            val = data["red"]
            self._red = val if val != _NO_CHANGE else self._red
        if "green" in data and isinstance(data["green"], int):
            val = data["green"]
            self._green = val if val != _NO_CHANGE else self._green
        if "blue" in data and isinstance(data["blue"], int):
            val = data["blue"]
            self._blue = val if val != _NO_CHANGE else self._blue
        if "white" in data and isinstance(data["white"], int):
            val = data["white"]
            self._white = val if val != _NO_CHANGE else self._white
        if "is_on" in data:
            self._is_on = bool(data["is_on"])
        elif max(self._red, self._green, self._blue, self._white) > 0:
            self._is_on = True
        else:
            self._is_on = False
        await self.status_update()


class LedPwmRgb(LedPwmColorBase):
    """Logical RGB channel (PWM outputs 1-3)."""


class LedPwmRgbw(LedPwmColorBase):
    """Logical RGBW channel (PWM outputs 1-4)."""

    def get_rgbw(self) -> tuple[int, int, int, int]:
        """Return RGBW on the bus 0-254 scale."""
        return (self._red, self._green, self._blue, self._white)
