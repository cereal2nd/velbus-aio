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
from velbusaio.message_fields import ByteField, DeclarativeMessage
from velbusaio.messages.module_status import PROGRAM_SELECTION

COMMAND_CODE = 0xEE


def _decode_bitmask_range(
    data: bytes, start_index: int, byte_count: int, first_id: int
) -> tuple[list[int], list[int]]:
    """Decode contiguous bitmask bytes into (set_ids, cleared_ids) lists."""
    ids_on: list[int] = []
    ids_off: list[int] = []
    for byte_offset in range(byte_count):
        byte_val = data[start_index + byte_offset]
        base = first_id + (byte_offset * 8)
        for bit in range(8):
            item_id = base + bit
            if byte_val & (1 << bit):
                ids_on.append(item_id)
            else:
                ids_off.append(item_id)
    return ids_on, ids_off


def _encode_bitmask_byte(ids_on: list[int], base: int) -> int:
    """Encode IDs in ``[base, base + 7]`` into a single bitmask byte."""
    result = 0
    for item_id in ids_on:
        offset = item_id - base
        if 0 <= offset < 8:
            result |= 1 << offset
    return result


@register(COMMAND_CODE)
class DaliModuleStatusMessage(DeclarativeMessage):
    """DALI Module Status message (command 0xEE) for VMBDALI / VMBDALI-20."""

    _command_code = COMMAND_CODE
    _data_length = 7
    _generates_data_to_binary = False

    part = ByteField(0)

    def __init__(self, address: int | None = None) -> None:
        """Initialize DALI Module Status message."""
        super().__init__(address)
        self.part = 0
        self._reset_fields()

    def _reset_fields(self) -> None:
        """Reset all decoded payload attributes to their default values."""
        self.channels_on: list[int] = []
        self.channels_off: list[int] = []
        self.groups_on: list[int] = []
        self.groups_off: list[int] = []
        self.selected_program: int = 0
        self.selected_program_str: str = PROGRAM_SELECTION[0]
        self.clock_alarm1_on: bool = False
        self.clock_alarm1_global: bool = False
        self.clock_alarm2_on: bool = False
        self.clock_alarm2_global: bool = False
        self.sunrise_enabled: bool = False
        self.sunset_enabled: bool = False
        self.dali_psu_enabled: bool = False
        self.dali_bus_voltage_ok: bool = False
        self.dali_config_in_progress: bool = False
        self.dali_test_mode: bool = False
        self.substitute_last_active_level: bool = False

    def _post_populate(self, data: bytes) -> None:
        """Parse part-specific status fields from the 7-byte payload."""
        self._reset_fields()
        if self.part == 1:
            self.channels_on, self.channels_off = _decode_bitmask_range(data, 1, 2, 1)
            self.groups_on, self.groups_off = _decode_bitmask_range(data, 3, 2, 0)
            alarm_prog = data[5]
            self.selected_program = alarm_prog & 0x03
            self.selected_program_str = PROGRAM_SELECTION[self.selected_program]
            self.clock_alarm1_on = bool(alarm_prog & (1 << 2))
            self.clock_alarm1_global = bool(alarm_prog & (1 << 3))
            self.clock_alarm2_on = bool(alarm_prog & (1 << 4))
            self.clock_alarm2_global = bool(alarm_prog & (1 << 5))
            self.sunrise_enabled = bool(alarm_prog & (1 << 6))
            self.sunset_enabled = bool(alarm_prog & (1 << 7))
            op_mode = data[6]
            self.dali_psu_enabled = bool(op_mode & (1 << 0))
            self.dali_bus_voltage_ok = bool(op_mode & (1 << 1))
            self.dali_config_in_progress = bool(op_mode & (1 << 2))
            self.dali_test_mode = bool(op_mode & (1 << 3))
            self.substitute_last_active_level = bool(op_mode & (1 << 4))
        elif self.part == 2:
            self.channels_on, self.channels_off = _decode_bitmask_range(data, 1, 6, 17)

    def data_to_binary(self) -> bytes:
        """Serialize message fields back to an 8-byte Velbus payload."""
        part_byte = int(self.part) & 0xFF
        if self.part == 1:
            alarm_prog = (
                (self.selected_program & 0x03)
                | (1 << 2 if self.clock_alarm1_on else 0)
                | (1 << 3 if self.clock_alarm1_global else 0)
                | (1 << 4 if self.clock_alarm2_on else 0)
                | (1 << 5 if self.clock_alarm2_global else 0)
                | (1 << 6 if self.sunrise_enabled else 0)
                | (1 << 7 if self.sunset_enabled else 0)
            )
            op_mode = (
                (1 << 0 if self.dali_psu_enabled else 0)
                | (1 << 1 if self.dali_bus_voltage_ok else 0)
                | (1 << 2 if self.dali_config_in_progress else 0)
                | (1 << 3 if self.dali_test_mode else 0)
                | (1 << 4 if self.substitute_last_active_level else 0)
            )
            return bytes(
                [
                    COMMAND_CODE,
                    part_byte,
                    _encode_bitmask_byte(self.channels_on, 1),
                    _encode_bitmask_byte(self.channels_on, 9),
                    _encode_bitmask_byte(self.groups_on, 0),
                    _encode_bitmask_byte(self.groups_on, 8),
                    alarm_prog,
                    op_mode,
                ]
            )
        if self.part == 2:
            return bytes(
                [
                    COMMAND_CODE,
                    part_byte,
                    *(
                        _encode_bitmask_byte(self.channels_on, 17 + (idx * 8))
                        for idx in range(6)
                    ),
                ]
            )
        return bytes([COMMAND_CODE, part_byte, 0, 0, 0, 0, 0, 0])
