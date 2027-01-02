"""Signum Manager channel id remapping without importing :mod:`velbusaio.module`."""

from __future__ import annotations

# Signum channelId -> velbus spec channel number when they differ. On these panels the
# temperature sensor, and the thermostat outputs behind it, are one higher in the specs.
CHANNEL_REMAPS: dict[int, dict[int, int]] = {
    # VMBGP1, VMBGP2, VMBGP4, VMBGP4PIR and their -2 versions
    **{
        module_type: {number: number + 1 for number in range(9, 18)}
        for module_type in (0x1E, 0x1F, 0x20, 0x2D, 0x3A, 0x3B, 0x3C, 0x3E)
    },
    # VMBGPO, VMBGPTC, VMBGPOD, VMBGPOD-2, VMBGPO-20
    **{
        module_type: {number: number + 1 for number in range(33, 43)}
        for module_type in (0x21, 0x25, 0x28, 0x3D, 0x57)
    },
}


def remap_channel_number(module_type_code: int, channel_id: int) -> int:
    """Map a Signum channelId to the velbus spec channel number."""
    per_type = CHANNEL_REMAPS.get(module_type_code, {})
    return per_type.get(channel_id, channel_id)
