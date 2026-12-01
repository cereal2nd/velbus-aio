"""Set Edge Color message class."""

from __future__ import annotations

from enum import IntEnum

from velbusaio.command_registry import register
from velbusaio.message_fields import BitField, DeclarativeMessage, Field

COMMAND_CODE = 0xD4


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

    apply_background_color = BitField(0, 0x01, as_bool=True, default=False)
    custom_color_palette = BitField(0, 0x80, as_bool=True, default=False)
    apply_to_left_edge = BitField(1, 0x01, as_bool=True, default=False)
    apply_to_top_edge = BitField(1, 0x02, as_bool=True, default=False)
    apply_to_right_edge = BitField(1, 0x04, as_bool=True, default=False)
    apply_to_bottom_edge = BitField(1, 0x08, as_bool=True, default=False)
    color_idx = BitField(2, 0x1F, default=0)

    apply_continuous_feedback_color = Field(default=False, serializable=False)
    apply_slow_blinking_feedback_color = Field(default=False, serializable=False)
    apply_fast_blinking_feedback_color = Field(default=False, serializable=False)
    apply_to_page = Field(default=None, serializable=False)
    apply_to_all_pages = Field(default=False, serializable=False)
    background_blinking = Field(default=False, serializable=False)
    turn_off = Field(default=False, serializable=False)
    custom_color_priority = Field(
        default=CustomColorPriority.LOW_PRIORITY, serializable=False
    )

    def _post_populate(self, data: bytes) -> None:
        if len(data) < 3:
            return
        byte_2 = data[0]
        self.custom_color_palette = bool(byte_2 & 0x80)
        self.apply_background_color = bool(byte_2 & 0x01)
        self.apply_continuous_feedback_color = bool(byte_2 & 0x02)
        self.apply_slow_blinking_feedback_color = bool(byte_2 & 0x04)
        self.apply_fast_blinking_feedback_color = bool(byte_2 & 0x08)
        if len(data) >= 2:
            byte_3 = data[1]
            self.apply_to_left_edge = bool(byte_3 & 0x01)
            self.apply_to_top_edge = bool(byte_3 & 0x02)
            self.apply_to_right_edge = bool(byte_3 & 0x04)
            self.apply_to_bottom_edge = bool(byte_3 & 0x08)
            page_nibble = byte_3 & 0xF0
            self.apply_to_all_pages = page_nibble == 0xF0
            if not self.apply_to_all_pages and page_nibble:
                self.apply_to_page = {
                    0x10: 2,
                    0x20: 3,
                    0x30: 4,
                    0x40: 5,
                    0x50: 6,
                    0x60: 7,
                    0x70: 8,
                }.get(page_nibble)
        if len(data) >= 3:
            byte_4 = data[2]
            self.color_idx = byte_4 & 0x1F
            self.background_blinking = bool(byte_4 & 0x80)
            self.turn_off = byte_4 == 0x00 and byte_2 == 0x00

    def data_to_binary(self) -> bytes:
        """:return: bytes"""
        if self.turn_off:
            return bytes([COMMAND_CODE, 0x00, 0x00, 0x00])

        byte_2 = 0x80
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
            page_map = {
                2: 0x10,
                3: 0x20,
                4: 0x30,
                5: 0x40,
                6: 0x50,
                7: 0x60,
                8: 0x70,
            }
            byte_3 |= page_map.get(int(self.apply_to_page), 0x00)

        byte_4 = 0x20 | (self.color_idx & 0x1F)
        if self.background_blinking:
            byte_4 |= 0x80
        return bytes([COMMAND_CODE, byte_2, byte_3, byte_4])


class SetCustomColorMessage(DeclarativeMessage):
    """Set Custom Color (Palette) message (DLC=6 variant)."""

    _command_code = COMMAND_CODE
    _auto_register = False

    palette_idx = Field(default=0, serializable=False)
    white_mode = Field(default=False, serializable=False)
    saturation = Field(default=127, serializable=False)
    red = Field(default=0, serializable=False)
    green = Field(default=0, serializable=False)
    blue = Field(default=0, serializable=False)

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
