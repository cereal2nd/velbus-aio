"""DALI Module Status message class (command 0xEE).

According to the VMBDALI / VMBDALI-20 protocol specification, command 0xEE
carries two 8-byte status frames identified by ``data[0]`` (``part`` 1 or 2):

- Part 1: on/off bitmasks for DALI channels A0..A15 (channels 1..16) and
  groups G0..G15 (groups 0..15), alarm and program selection flags, and
  DALI operating mode flags.
- Part 2: on/off bitmasks for DALI channels A16..A63 (channels 17..64).
"""

from __future__ import annotations

from velbusaio.command_registry import register
from velbusaio.message_fields import ByteField, ComputedField, DeclarativeMessage
from velbusaio.messages.module_status import PROGRAM_SELECTION

COMMAND_CODE = 0xEE


def _decode_bitmask(
    data: bytes, start_index: int, byte_count: int, first_id: int, *, state: bool
) -> list[int]:
    """Decode contiguous bitmask bytes into IDs matching ``state``."""
    return [
        first_id + (byte_offset * 8) + bit
        for byte_offset in range(byte_count)
        for bit in range(8)
        if bool(data[start_index + byte_offset] & (1 << bit)) is state
    ]


def _parse_channels(data: bytes, *, state: bool) -> list[int]:
    """Parse on/off DALI channel IDs for Part 1 (1..16) or Part 2 (17..64)."""
    if data[0] == 1:
        return _decode_bitmask(data, 1, 2, 1, state=state)
    if data[0] == 2:
        return _decode_bitmask(data, 1, 6, 17, state=state)
    return []


def _parse_groups(data: bytes, *, state: bool) -> list[int]:
    """Parse on/off DALI group IDs (0..15) for Part 1."""
    if data[0] == 1:
        return _decode_bitmask(data, 3, 2, 0, state=state)
    return []


def _part1_flag(byte_index: int, mask: int) -> ComputedField:
    """Create a ComputedField for a boolean flag present only in Part 1."""
    return ComputedField(
        parser=lambda data: data[0] == 1 and bool(data[byte_index] & mask),
        default=False,
    )


@register(COMMAND_CODE)
class DaliModuleStatusMessage(DeclarativeMessage):
    """DALI Module Status message (command 0xEE) for VMBDALI / VMBDALI-20."""

    _command_code = COMMAND_CODE
    _data_length = 7
    _generates_data_to_binary = False

    part = ByteField(0)
    channels_on = ComputedField(
        parser=lambda data: _parse_channels(data, state=True),
        default=[],
    )
    channels_off = ComputedField(
        parser=lambda data: _parse_channels(data, state=False),
        default=[],
    )
    groups_on = ComputedField(
        parser=lambda data: _parse_groups(data, state=True),
        default=[],
    )
    groups_off = ComputedField(
        parser=lambda data: _parse_groups(data, state=False),
        default=[],
    )
    selected_program = ComputedField(
        parser=lambda data: data[5] & 0x03 if data[0] == 1 else 0,
        default=0,
    )
    selected_program_str = ComputedField(
        parser=lambda data: PROGRAM_SELECTION[data[5] & 0x03 if data[0] == 1 else 0],
        default=PROGRAM_SELECTION[0],
    )
    clock_alarm1_on = _part1_flag(5, 1 << 2)
    clock_alarm1_global = _part1_flag(5, 1 << 3)
    clock_alarm2_on = _part1_flag(5, 1 << 4)
    clock_alarm2_global = _part1_flag(5, 1 << 5)
    sunrise_enabled = _part1_flag(5, 1 << 6)
    sunset_enabled = _part1_flag(5, 1 << 7)
    dali_psu_enabled = _part1_flag(6, 1 << 0)
    dali_bus_voltage_ok = _part1_flag(6, 1 << 1)
    dali_config_in_progress = _part1_flag(6, 1 << 2)
    dali_test_mode = _part1_flag(6, 1 << 3)
    substitute_last_active_level = _part1_flag(6, 1 << 4)
