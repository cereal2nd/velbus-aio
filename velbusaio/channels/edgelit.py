"""Edge-lit panel ambient properties and per-button feedback channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Literal

from velbusaio.bus.manager.edge_color_payload import ambient_payload, feedback_payload
from velbusaio.channels.base import Channel
from velbusaio.command_effects import SetEdgeColorProperty, SetLed
from velbusaio.edge_color_palette import (
    AMBIENT_PALETTE_INDEX,
    MANAGER_AMBIENT_PROPERTY,
    MANAGER_FEEDBACK_PROPERTY,
    AmbientEdge,
    feedback_palette_index,
)
from velbusaio.message import Message
from velbusaio.messages.clear_led import ClearLedMessage
from velbusaio.messages.edge_set_color import SetCustomColorMessage, SetEdgeColorMessage
from velbusaio.messages.fast_blinking_led import FastBlinkingLedMessage
from velbusaio.messages.set_led import SetLedMessage
from velbusaio.messages.slow_blinking_led import SlowBlinkingLedMessage
from velbusaio.properties import Property

if TYPE_CHECKING:
    from velbusaio.module import Module

FeedbackMode = Literal["steady", "slow", "fast"]

_EDGE_APPLY: dict[AmbientEdge, dict[str, bool]] = {
    "bottom": {"bottom": True, "left": False, "top": False, "right": False},
    "left": {"bottom": False, "left": True, "top": False, "right": False},
    "top": {"bottom": False, "left": False, "top": True, "right": False},
    "right": {"bottom": False, "left": False, "top": False, "right": True},
}


def _ha_brightness_to_velbus(brightness: int) -> int:
    return max(0, min(127, brightness // 2))


class EdgeLitAmbient(Property):
    """Ambient edge color on the module main address (one edge per entity)."""

    def __init__(
        self,
        module: Module,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        *,
        edge: AmbientEdge,
        property_key: str | None = None,
    ) -> None:
        """Initialize ambient edge color for one panel side."""
        super().__init__(module, name, writer, property_key=property_key)
        assert edge in AMBIENT_PALETTE_INDEX
        self._edge_lit = edge
        self._red = 0
        self._green = 0
        self._blue = 0
        self._brightness = 0
        self._is_on = False

    def get_categories(self) -> list[str]:
        """Return entity categories for Home Assistant discovery."""
        return ["edgeLit"]

    def get_sensor_types(self) -> list[str]:
        """Return Velbus sensor types (none for edge-lit)."""
        return []

    def is_sub_device(self) -> bool:
        """Ambient edges belong on the module device."""
        return False

    def get_property_key(self) -> str:
        """Return stable property key for state mapping."""
        return f"EdgeLitAmbient_{self._edge_lit}"

    def get_ambient_edge(self) -> AmbientEdge:
        """Return which panel edge this entity controls."""
        return self._edge_lit

    def get_rgb(self) -> tuple[int, int, int]:
        """Return current RGB components."""
        return (self._red, self._green, self._blue)

    def get_brightness(self) -> int:
        """Return brightness on the HA 0-255 scale."""
        return self._brightness * 2

    def is_on(self) -> bool:
        """Return whether the ambient edge is lit."""
        return self._is_on

    async def apply_rgb(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int,
        *,
        turn_off: bool = False,
    ) -> None:
        """Set ambient edge color (raw bus or Signum property PUT)."""
        velbus_brightness = _ha_brightness_to_velbus(brightness)
        if turn_off or (red == green == blue == 0 and brightness == 0):
            turn_off = True

        if self._module.manager_transport_active():
            payload = ambient_payload(
                self._edge_lit,
                red,
                green,
                blue,
                velbus_brightness,
                turn_off=turn_off,
            )
            await self._module.apply_manager_command_effect(
                self.get_module_address(),
                SetEdgeColorProperty(MANAGER_AMBIENT_PROPERTY[self._edge_lit], payload),
            )
        else:
            addr = self.get_module_address()
            palette = AMBIENT_PALETTE_INDEX[self._edge_lit]
            if turn_off:
                msg = SetEdgeColorMessage(addr)
                msg.turn_off = True
                msg.apply_background_color = True
                edges = _EDGE_APPLY[self._edge_lit]
                msg.apply_to_bottom_edge = edges["bottom"]
                msg.apply_to_left_edge = edges["left"]
                msg.apply_to_top_edge = edges["top"]
                msg.apply_to_right_edge = edges["right"]
                await self._writer(msg)
            else:
                custom = SetCustomColorMessage(addr)
                custom.palette_idx = palette
                custom.red = red
                custom.green = green
                custom.blue = blue
                custom.saturation = velbus_brightness
                await self._writer(custom)
                apply = SetEdgeColorMessage(addr)
                apply.apply_background_color = True
                apply.color_idx = palette
                edges = _EDGE_APPLY[self._edge_lit]
                apply.apply_to_bottom_edge = edges["bottom"]
                apply.apply_to_left_edge = edges["left"]
                apply.apply_to_top_edge = edges["top"]
                apply.apply_to_right_edge = edges["right"]
                await self._writer(apply)

        if not turn_off:
            self._red, self._green, self._blue = red, green, blue
            self._brightness = velbus_brightness
            self._is_on = True
        else:
            self._is_on = False
        await self.status_update()


class EdgeLitFeedbackBase(Channel):
    """Shared feedback edge-light configuration for one button channel + mode."""

    _feedback_mode: FeedbackMode

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        button_channel: int,
        *,
        mode: FeedbackMode,
    ) -> None:
        """Initialize feedback edge color for one button and blink mode."""
        super().__init__(
            module,
            button_channel,
            name,
            False,
            False,
            writer,
            module.get_address(),
        )
        self._item_num = num
        self._button_channel = button_channel
        self._feedback_mode = mode
        self._red = 0
        self._green = 0
        self._blue = 0
        self._brightness = 0
        self._is_on = False

    def get_channel_number(self) -> int:
        """Return linked push-button channel number."""
        return self._button_channel

    def is_sub_device(self) -> bool:
        """Feedback edge colors live on the module device, not per button."""
        return False

    def get_categories(self) -> list[str]:
        """Return entity categories for Home Assistant discovery."""
        return ["edgeLit"]

    def get_sensor_types(self) -> list[str]:
        """Return Velbus sensor types (none for edge-lit)."""
        return []

    def get_property_key(self) -> str:
        """Return stable property key for state mapping."""
        return f"edge_feedback_{self._feedback_mode}_{self._button_channel}"

    def get_feedback_mode(self) -> FeedbackMode:
        """Return steady, slow, or fast feedback mode."""
        return self._feedback_mode

    def get_rgb(self) -> tuple[int, int, int]:
        """Return current RGB components."""
        return (self._red, self._green, self._blue)

    def get_brightness(self) -> int:
        """Return brightness on the HA 0-255 scale."""
        return self._brightness * 2

    def is_on(self) -> bool:
        """Return whether feedback edge lighting is active."""
        return self._is_on

    def _send_address(self) -> int:
        return self.get_module_address("Button")

    async def _set_led(self, on: bool) -> None:
        led_mode: Literal["on", "off", "slow", "fast"] = "off"
        if on:
            feedback_to_led: dict[FeedbackMode, Literal["on", "slow", "fast"]] = {
                "steady": "on",
                "slow": "slow",
                "fast": "fast",
            }
            led_mode = feedback_to_led[self._feedback_mode]
        if self._module.manager_transport_active():
            await self._module.apply_manager_command_effect(
                self._send_address(),
                SetLed(channel=self._button_channel, mode=led_mode),
            )
            return
        if not on:
            clear_msg = ClearLedMessage(self._send_address())
            clear_msg.leds = [self._button_channel]
            await self._writer(clear_msg)
            return
        led_msg: Message
        if self._feedback_mode == "steady":
            led_msg = SetLedMessage(self._send_address())
        elif self._feedback_mode == "slow":
            led_msg = SlowBlinkingLedMessage(self._send_address())
        else:
            led_msg = FastBlinkingLedMessage(self._send_address())
        led_msg.leds = [self._button_channel]
        await self._writer(led_msg)

    async def apply_rgb(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int,
        *,
        turn_off: bool = False,
        activate: bool = False,
    ) -> None:
        """Set feedback edge color; optionally activate the button LED."""
        velbus_brightness = _ha_brightness_to_velbus(brightness)
        if turn_off or (red == green == blue == 0 and brightness == 0):
            turn_off = True

        if self._module.manager_transport_active():
            payload = feedback_payload(
                self._feedback_mode,
                red,
                green,
                blue,
                velbus_brightness,
                turn_off=turn_off,
            )
            await self._module.apply_manager_command_effect(
                self._send_address(),
                SetEdgeColorProperty(
                    MANAGER_FEEDBACK_PROPERTY,
                    payload,
                    channel=self._button_channel,
                ),
            )
        else:
            addr = self._send_address()
            palette = feedback_palette_index(self._button_channel)
            if turn_off:
                msg = SetEdgeColorMessage(addr)
                msg.turn_off = True
                if self._feedback_mode == "steady":
                    msg.apply_continuous_feedback_color = True
                elif self._feedback_mode == "slow":
                    msg.apply_slow_blinking_feedback_color = True
                else:
                    msg.apply_fast_blinking_feedback_color = True
                await self._writer(msg)
            else:
                custom = SetCustomColorMessage(addr)
                custom.palette_idx = palette
                custom.red = red
                custom.green = green
                custom.blue = blue
                custom.saturation = velbus_brightness
                await self._writer(custom)
                apply = SetEdgeColorMessage(addr)
                apply.color_idx = palette
                if self._feedback_mode == "steady":
                    apply.apply_continuous_feedback_color = True
                elif self._feedback_mode == "slow":
                    apply.apply_slow_blinking_feedback_color = True
                else:
                    apply.apply_fast_blinking_feedback_color = True
                await self._writer(apply)

        if not turn_off:
            self._red, self._green, self._blue = red, green, blue
            self._brightness = velbus_brightness
        if activate:
            await self._set_led(not turn_off)
        self._is_on = not turn_off and (activate or self._is_on)
        await self.status_update()


class EdgeLitFeedbackSteady(EdgeLitFeedbackBase):
    """Continuous feedback edge color."""

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        button_channel: int,
    ) -> None:
        """Wire continuous feedback edge color."""
        super().__init__(module, num, name, writer, button_channel, mode="steady")


class EdgeLitFeedbackSlow(EdgeLitFeedbackBase):
    """Slow-blinking feedback edge color."""

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        button_channel: int,
    ) -> None:
        """Wire slow-blinking feedback edge color."""
        super().__init__(module, num, name, writer, button_channel, mode="slow")


class EdgeLitFeedbackFast(EdgeLitFeedbackBase):
    """Fast-blinking feedback edge color."""

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        writer: Callable[[Message], Awaitable[None]],
        button_channel: int,
    ) -> None:
        """Wire fast-blinking feedback edge color."""
        super().__init__(module, num, name, writer, button_channel, mode="fast")


def build_feedback_channels(
    module: Module,
    writer: Callable[[Message], Awaitable[None]],
    button_channels: list[int],
    modes: list[str],
) -> dict[int, EdgeLitFeedbackBase]:
    """Create synthetic feedback edge-lit channel items."""
    items: dict[int, EdgeLitFeedbackBase] = {}
    item_num = 0
    for button in button_channels:
        for mode in modes:
            item_num += 1
            name = f"Feedback {mode} button {button}"
            if mode == "steady":
                items[item_num] = EdgeLitFeedbackSteady(
                    module, item_num, name, writer, button
                )
            elif mode == "slow":
                items[item_num] = EdgeLitFeedbackSlow(
                    module, item_num, name, writer, button
                )
            elif mode == "fast":
                items[item_num] = EdgeLitFeedbackFast(
                    module, item_num, name, writer, button
                )
    return items
