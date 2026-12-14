"""VMB4LEDPWM-20 logical RGB and RGBW channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Final, cast

from velbusaio.channels._command import _command_message
from velbusaio.channels.base import Channel
from velbusaio.command_effects import SetLedPwmColor
from velbusaio.message import Message
from velbusaio.messages.set_color import SetColorMessage

if TYPE_CHECKING:
    from velbusaio.module import Module

_NO_CHANGE = 255
DEFAULT_LED_PWM_COLOR: Final = (254, 254, 254, 0)


def _clamp_bus(value: int) -> int:
    """Map 0-255 inputs to bus 0-254; 255 means no change on RX only."""
    if value >= 255:
        return 254
    return max(0, min(254, int(value)))


def scale_color_components(
    components: tuple[int, ...], old_brightness: int, new_brightness: int
) -> tuple[int, ...]:
    """Scale colour components when only the brightness level changes."""
    safe_old = old_brightness if old_brightness > 0 else 1
    factor = new_brightness / safe_old

    def _scale(component: int) -> int:
        if component == 0:
            return 0
        if old_brightness <= 0:
            return max(0, min(255, int(max(component, 1) * factor)))
        return max(0, min(255, int(component * factor)))

    return tuple(_scale(component) for component in components)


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
        self._color_reference: tuple[int, int, int, int] | None = None
        self._reference_brightness = 0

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

    def get_rgbw(self) -> tuple[int, int, int, int]:
        """Return RGBW on the HA 0-255 scale (white is zero on RGB channels)."""
        return (*self.get_rgb(), 0)

    def get_brightness(self) -> int:
        """Return brightness as the max RGBW component."""
        red, green, blue, white = self.get_rgbw()
        return max(red, green, blue, white)

    def remember_color(
        self,
        red: int,
        green: int,
        blue: int,
        white: int = 0,
        *,
        reference_brightness: int | None = None,
    ) -> None:
        """Store unscaled colour for brightness-only adjustments."""
        self._color_reference = (red, green, blue, white)
        self._reference_brightness = reference_brightness or max(
            red, green, blue, white
        )

    def _reference_or_live(self) -> tuple[tuple[int, int, int, int], int]:
        if self._color_reference is not None and self._reference_brightness > 0:
            return self._color_reference, self._reference_brightness
        rgbw = self.get_rgbw()
        return rgbw, self.get_brightness()

    async def set_brightness_only(self, brightness: int) -> None:
        """Apply a new brightness level, scaling from the stored colour reference."""
        reference, reference_brightness = self._reference_or_live()
        red, green, blue, white = reference
        if max(red, green, blue, white) == 0:
            self.remember_color(*DEFAULT_LED_PWM_COLOR)
            scaled = scale_color_components(DEFAULT_LED_PWM_COLOR, 254, brightness)
        else:
            scaled = scale_color_components(reference, reference_brightness, brightness)
        red, green, blue, white = (
            int(scaled[0]),
            int(scaled[1]),
            int(scaled[2]),
            int(scaled[3]),
        )
        await self.set_color(red, green, blue, brightness=brightness, white=white)

    async def set_rgbw_color(
        self,
        red: int,
        green: int,
        blue: int,
        white: int,
        *,
        brightness: int,
        reference_brightness: int | None = None,
    ) -> None:
        """Set RGBW and remember the colour for later brightness changes."""
        color_brightness = max(red, green, blue, white)
        self.remember_color(
            red,
            green,
            blue,
            white,
            reference_brightness=reference_brightness or color_brightness,
        )
        await self.set_color(red, green, blue, brightness=brightness, white=white)

    async def set_rgbw_preserve_brightness(
        self,
        red: int,
        green: int,
        blue: int,
        white: int,
    ) -> None:
        """Set RGBW while keeping the current brightness when already on."""
        color_brightness = max(red, green, blue, white)
        brightness = (
            self.get_brightness()
            if self.is_on() and self.get_brightness()
            else color_brightness
        )
        brightness = brightness or color_brightness
        await self.set_rgbw_color(red, green, blue, white, brightness=brightness)

    async def set_rgb_color(
        self,
        red: int,
        green: int,
        blue: int,
        *,
        brightness: int,
        reference_brightness: int | None = None,
    ) -> None:
        """Set RGB and remember the colour for later brightness changes."""
        self.remember_color(
            red,
            green,
            blue,
            0,
            reference_brightness=reference_brightness or max(red, green, blue),
        )
        await self.set_color(red, green, blue, brightness=brightness, white=0)

    async def set_rgb_preserve_brightness(
        self,
        red: int,
        green: int,
        blue: int,
    ) -> None:
        """Set RGB while keeping the current brightness when already on."""
        brightness = max(red, green, blue)
        if self.is_on():
            brightness = self.get_brightness() or brightness
        await self.set_rgb_color(red, green, blue, brightness=brightness)

    async def turn_on_restored(self, *, already_on: bool) -> None:
        """Reapply stored colour or turn on with a default white."""
        if already_on:
            red, green, blue, white = self.get_rgbw()
            brightness = self.get_brightness()
            self.remember_color(
                red, green, blue, white, reference_brightness=brightness
            )
            await self.set_color(red, green, blue, brightness=brightness, white=white)
            return

        red, green, blue, white = self.get_rgbw()
        stored_brightness = self.get_brightness()
        if max(red, green, blue, white) > 0:
            brightness = stored_brightness or max(red, green, blue, white)
            self.remember_color(
                red, green, blue, white, reference_brightness=brightness
            )
            await self.set_color(red, green, blue, brightness=brightness, white=white)
            return

        red, green, blue, white = DEFAULT_LED_PWM_COLOR
        self.remember_color(red, green, blue, white)
        await self.set_color(red, green, blue, brightness=254, white=0)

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
