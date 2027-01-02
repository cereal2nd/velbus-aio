"""Resolve Signum channel snapshots to velbusaio channel numbers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from velbusaio.bus.manager import channel_remap
from velbusaio.channels import Button, Channel

if TYPE_CHECKING:
    from velbusaio.module_state import ModuleMixinState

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


def find_signum_channel(
    module: ModuleMixinState, ch_data: dict[str, Any]
) -> tuple[int, Channel | None] | None:
    """Return the slot and the velbusaio channel of a Signum channel actor.

    Returns None for a channel to skip. The number alone is not enough: some modules
    number their local push buttons like their relays or temperature sensor.
    """
    slot = resolve_signum_channel_slot(module.get_type(), ch_data)
    if slot is None:
        return None
    channel = module.get_channels().get(slot) or module.get_led_pwm_items().get(slot)
    is_push_button = str(ch_data.get("channelType")).lower() == "pushbutton"
    if is_push_button and channel is not None and not isinstance(channel, Button):
        return None
    return slot, channel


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
