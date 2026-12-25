"""VMB4LEDPWM-20 channel configuration (RGB/RGBW vs four dimmers)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

from velbusaio.channels.dimmer import Dimmer
import velbusaio.channels.led_pwm as led_pwm_channels
from velbusaio.channels.led_pwm import LedPwmColorBase
from velbusaio.messages.dim_value_status import DimValueStatus
from velbusaio.module_state import ModuleMixinState
from velbusaio.panel_schema import load_module_spec

RGB_SLOT = 5
RGBW_SLOT = 6


@dataclass(frozen=True)
class LogicalChannelSpec:
    """One logical RGB or RGBW actor mapped to PWM component channels."""

    slot: int
    bus_channel: int
    components: tuple[int, ...]
    channel_type: str
    name: str


def _hex_addr(value: str) -> int:
    return int(value, 16)


def led_pwm_spec(module: ModuleMixinState) -> dict[str, Any] | None:
    """Return the LedPwm block from the module JSON spec."""
    spec = module.get_module_spec().get("LedPwm")
    return cast("dict[str, Any]", spec) if isinstance(spec, dict) else None


def _device_type_byte(
    cache: dict[int, int], spec: dict[str, Any], chan_key: str
) -> int | None:
    addresses = spec.get("DeviceTypeAddress") or {}
    addr_s = addresses.get(chan_key)
    if not addr_s:
        return None
    return cache.get(_hex_addr(addr_s))


def _type_name(spec: dict[str, Any], byte_val: int | None) -> str | None:
    if byte_val is None:
        return None
    for name, code in (spec.get("DeviceTypes") or {}).items():
        if int(code) == byte_val:
            return str(name)
    return None


def detect_led_pwm_mode(
    module: ModuleMixinState, memory_cache: dict[int, int] | None = None
) -> str:
    """Detect configured LED PWM mode from EEPROM device-type bytes."""
    spec = led_pwm_spec(module)
    if not spec:
        return "four_dimmer"

    min_build = spec.get("MinBuild")
    if min_build and module.get_build():
        reported = module.get_build()
        if reported < min_build:
            return "four_dimmer"

    cache = memory_cache
    if cache is None:
        mem = module.get_memory()
        cache = mem.cache if mem is not None else {}

    modes = spec.get("Modes") or {}
    for mode_name, mode_data in modes.items():
        match = mode_data.get("match") or {}
        if not match:
            continue
        ok = True
        for chan_key, type_name in match.items():
            expected = (spec.get("DeviceTypes") or {}).get(type_name)
            if expected is None:
                ok = False
                break
            actual = _device_type_byte(cache, spec, str(chan_key).zfill(2))
            if actual != int(expected):
                ok = False
                break
        if ok:
            return str(mode_name)
    return "four_dimmer"


def logical_specs_for_mode(
    module: ModuleMixinState, mode_name: str
) -> list[LogicalChannelSpec]:
    """Return logical RGB/RGBW channel definitions for a mode."""
    spec = led_pwm_spec(module)
    if not spec:
        return []
    mode_data = (spec.get("Modes") or {}).get(mode_name) or {}
    logical = mode_data.get("logical") or {}
    slots = spec.get("LogicalSlots") or {}
    result: list[LogicalChannelSpec] = []
    for key, entry in logical.items():
        slot_spec = slots.get(key) or {}
        result.append(
            LogicalChannelSpec(
                slot=int(entry["slot"]),
                bus_channel=int(entry.get("busChannel", 1)),
                components=tuple(int(c) for c in entry.get("components", [])),
                channel_type=str(slot_spec.get("Type", "")),
                name=str(slot_spec.get("Name", key)),
            )
        )
    return result


def exposed_physical_channels(module: ModuleMixinState, mode_name: str) -> set[int]:
    """Return dimmer channel numbers that stay visible in this mode."""
    spec = led_pwm_spec(module)
    if not spec:
        return {1, 2, 3, 4}
    mode_data = (spec.get("Modes") or {}).get(mode_name) or {}
    return {int(ch) for ch in mode_data.get("expose", [])}


def load_led_pwm_spec(type_id: int) -> dict[str, Any] | None:
    """Load LedPwm from merged module spec for a type id."""
    led = load_module_spec(type_id).get("LedPwm")
    return cast("dict[str, Any]", led) if isinstance(led, dict) else None


async def apply_led_pwm_layout(module: ModuleMixinState, mode_name: str) -> None:
    """Hide unused dimmers and create logical RGB/RGBW channel items."""
    exposed = exposed_physical_channels(module, mode_name)
    for num, channel in module.get_channels().items():
        if isinstance(channel, Dimmer):
            channel.set_hidden(num not in exposed)
    module.reset_led_pwm_items()
    writer = module.get_channel_writer()
    for spec in logical_specs_for_mode(module, mode_name):
        cls = getattr(led_pwm_channels, spec.channel_type)
        module.register_led_pwm_item(
            spec.slot,
            cls(
                module,
                spec.slot,
                spec.name,
                writer,
                module.get_address(),
                bus_channel=spec.bus_channel,
            ),
        )
    module.set_led_pwm_mode(mode_name)


async def refresh_led_pwm_layout(module: ModuleMixinState) -> None:
    """Re-detect EEPROM mode and apply channel layout."""
    mode = detect_led_pwm_mode(module)
    await apply_led_pwm_layout(module, mode)


async def handle_dim_value_status(
    module: ModuleMixinState, message: DimValueStatus
) -> None:
    """Parse DimValueStatus for VMB4LEDPWM-20 (0xA5)."""
    mode = module.get_led_pwm_mode()
    values = list(message.dim_values)
    first_ch = int(message.channel)
    led_items = module.get_led_pwm_items()

    if mode == "four_dimmer":
        for channel, dim_value in message.iter_channel_values():
            await module.update_channel(channel, {"state": dim_value})
        return

    if mode == "rgb_dimmer":
        if first_ch == 1 and len(values) >= 3 and RGB_SLOT in led_items:
            item = led_items[RGB_SLOT]
            if isinstance(item, LedPwmColorBase):
                await item.apply_color_state(
                    merge_dim_value_rgb_update(
                        item, red=values[0], green=values[1], blue=values[2]
                    )
                )
        elif values and values[0] != DimValueStatus.NO_CHANGE:
            await module.update_channel(first_ch, {"state": values[0]})
        return

    if mode == "rgbw" and len(values) >= 4 and RGBW_SLOT in led_items:
        item = led_items[RGBW_SLOT]
        if isinstance(item, LedPwmColorBase):
            await item.apply_color_state(
                merge_dim_value_rgb_update(
                    item,
                    red=values[0],
                    green=values[1],
                    blue=values[2],
                    white=values[3],
                )
            )


def led_pwm_device_type_addresses(module: ModuleMixinState) -> set[int]:
    """EEPROM addresses for the per-channel device-type byte."""
    spec = led_pwm_spec(module)
    if not spec:
        return set()
    out: set[int] = set()
    for addr in (spec.get("DeviceTypeAddress") or {}).values():
        out.add(_hex_addr(str(addr)))
    return out


def merge_dim_value_rgb_update(
    channel: object,
    *,
    red: int,
    green: int,
    blue: int,
    white: int | None = None,
) -> dict[str, object]:
    """Build channel update dict from a 0xA5 RGB(W) payload (255 = no change)."""
    old_red = getattr(channel, "_red", 0)
    old_green = getattr(channel, "_green", 0)
    old_blue = getattr(channel, "_blue", 0)
    old_white = getattr(channel, "_white", 0)
    new_red = old_red if red == DimValueStatus.NO_CHANGE else red
    new_green = old_green if green == DimValueStatus.NO_CHANGE else green
    new_blue = old_blue if blue == DimValueStatus.NO_CHANGE else blue
    out: dict[str, object] = {
        "red": new_red,
        "green": new_green,
        "blue": new_blue,
    }
    if white is not None:
        out["white"] = old_white if white == DimValueStatus.NO_CHANGE else white
    brightness = max(new_red, new_green, new_blue)
    white_level = out.get("white", 0)
    out["is_on"] = brightness > 0 or (
        white is not None and isinstance(white_level, int) and white_level > 0
    )
    return out
