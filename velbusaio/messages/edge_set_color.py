"""Set Edge Color message class."""

from __future__ import annotations

from enum import IntEnum

from velbusaio.command_registry import register
from velbusaio.message_fields import (
    BitField,
    ByteField,
    ComputedField,
    DeclarativeMessage,
    Field,
)

COMMAND_CODE = 0xD4

_PAGE_NIBBLE_TO_PAGE: dict[int, int] = {
    0x10: 2,
    0x20: 3,
    0x30: 4,
    0x40: 5,
    0x50: 6,
    0x60: 7,
    0x70: 8,
}
_PAGE_TO_NIBBLE: dict[int, int] = {
    page: nibble for nibble, page in _PAGE_NIBBLE_TO_PAGE.items()
}


class CustomColorPriority(IntEnum):
    """Custom Color Priority enum."""

    LOW_PRIORITY = 1
    MID_PRIORITY = 2
    HIGH_PRIORITY = 3


@register(COMMAND_CODE)
class SetEdgeColorMessage(DeclarativeMessage):
    """Set Edge Color message (DLC=4 variant)."""

    _command_code = COMMAND_CODE
    _priority = None
    _data_length = 3

    apply_background_color = BitField(0, 0x01, as_bool=True, default=False)
    apply_continuous_feedback_color = BitField(0, 0x02, as_bool=True, default=False)
    apply_slow_blinking_feedback_color = BitField(0, 0x04, as_bool=True, default=False)
    apply_fast_blinking_feedback_color = BitField(0, 0x08, as_bool=True, default=False)
    custom_color_palette = BitField(0, 0x80, as_bool=True, default=False)
    apply_to_left_edge = BitField(1, 0x01, as_bool=True, default=False)
    apply_to_top_edge = BitField(1, 0x02, as_bool=True, default=False)
    apply_to_right_edge = BitField(1, 0x04, as_bool=True, default=False)
    apply_to_bottom_edge = BitField(1, 0x08, as_bool=True, default=False)
    apply_to_all_pages = ComputedField(
        parser=lambda data: (data[1] & 0xF0) == 0xF0,
        default=False,
    )
    apply_to_page = ComputedField(
        parser=lambda data: _PAGE_NIBBLE_TO_PAGE.get(data[1] & 0xF0),
        default=None,
    )
    color_idx = BitField(2, 0x1F, default=0)
    background_blinking = BitField(2, 0x80, as_bool=True, default=False)
    turn_off = ComputedField(
        parser=lambda data: data[2] == 0x00 and data[0] == 0x00,
        default=False,
    )
    custom_color_priority = Field(
        default=CustomColorPriority.LOW_PRIORITY, serializable=False
    )

    def data_to_binary(self) -> bytes:
        """:return: bytes"""
        turning_light_off = bool(self.turn_off)
        byte_2 = 0x00 if turning_light_off else 0x80
        if self.apply_background_color:
            byte_2 |= 0x01
        if self.apply_continuous_feedback_color:
            byte_2 |= 0x02
        if self.apply_slow_blinking_feedback_color:
            byte_2 |= 0x04
        if self.apply_fast_blinking_feedback_color:
            byte_2 |= 0x08

        byte_3 = 0x00
        if self.apply_to_left_edge:
            byte_3 |= 0x01
        if self.apply_to_top_edge:
            byte_3 |= 0x02
        if self.apply_to_right_edge:
            byte_3 |= 0x04
        if self.apply_to_bottom_edge:
            byte_3 |= 0x08
        if self.apply_to_all_pages:
            byte_3 |= 0xF0
        elif self.apply_to_page is not None:
            byte_3 |= _PAGE_TO_NIBBLE.get(int(self.apply_to_page), 0x00)

        if turning_light_off:
            byte_4 = 0x00
        else:
            byte_4 = 0x20 | (self.color_idx & 0x1F)
            if self.background_blinking:
                byte_4 |= 0x80
        return bytes([COMMAND_CODE, byte_2, byte_3, byte_4])


class SetCustomColorMessage(DeclarativeMessage):
    """Set Custom Color (Palette) message (DLC=6 variant)."""

    _command_code = COMMAND_CODE
    _data_length = 5
    _auto_register = False

    palette_idx = BitField(0, 0x1F, default=0)
    white_mode = BitField(1, 0x80, as_bool=True, default=False)
    saturation = BitField(1, 0x7F, default=127)
    red = ByteField(2, default=0)
    green = ByteField(3, default=0)
    blue = ByteField(4, default=0)

    def data_to_binary(self) -> bytes:
        """:return: bytes"""
        byte_3 = (0x80 if self.white_mode else 0x00) | (self.saturation & 0x7F)
        return bytes(
            [
                COMMAND_CODE,
                self.palette_idx & 0x1F,
                byte_3,
                self.red,
                self.green,
                self.blue,
            ]
        )
