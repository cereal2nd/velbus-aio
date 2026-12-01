"""Resolve Signum channel snapshots to velbusaio channel numbers."""

from __future__ import annotations

from typing import Any

from velbusaio.bus.manager import channel_remap

remap_channel_number = channel_remap.remap_channel_number

RGB_SLOT = 5
RGBW_SLOT = 6


def resolve_signum_channel_slot(
    module_type_code: int, ch_data: dict[str, Any]
) -> int | None:
    """Map a Signum channel actor to the velbusaio channel slot."""
    if ch_data.get("isVisible") is False:
        return None
    channel_id = int(ch_data["channelId"])
    if module_type_code != 0x06:
        return remap_channel_number(module_type_code, channel_id)
    channel_type = str(ch_data.get("channelType", "dimmer")).lower()
    if channel_type == "rgb":
        return RGB_SLOT
    if channel_type == "rgbw":
        return RGBW_SLOT
    return channel_id


def detect_led_pwm_mode_from_signum(channels: list[dict[str, Any]]) -> str:
    """Infer LED PWM layout from visible Signum channel types."""
    visible_types = {
        str(ch.get("channelType", "")).lower()
        for ch in channels
        if ch.get("isVisible", True) is not False
    }
    if "rgbw" in visible_types:
        return "rgbw"
    if "rgb" in visible_types:
        return "rgb_dimmer"
    return "four_dimmer"
