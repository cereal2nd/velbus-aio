"""Golden tests for SetEdgeColorMessage encoding (Signum parity)."""

from velbusaio.messages.edge_set_color import SetCustomColorMessage, SetEdgeColorMessage


class TestSetEdgeColorMessageEncoding:
    """D4 DLC=4 packet layout."""

    def test_module_background_left_golden(self) -> None:
        """Match GeneralCommandTests EdgeColorD4_backgroundcolor apply packet."""
        msg = SetEdgeColorMessage()
        msg.apply_background_color = True
        msg.color_idx = 1
        msg.apply_to_left_edge = True
        assert msg.data_to_binary() == bytes([0xD4, 0x81, 0x01, 0x21])

    def test_feedback_slow_golden(self) -> None:
        """Feedback slow blink uses byte2 bits 0x80 | 0x04."""
        msg = SetEdgeColorMessage()
        msg.apply_slow_blinking_feedback_color = True
        msg.color_idx = 0
        assert msg.data_to_binary() == bytes([0xD4, 0x84, 0x00, 0x20])

    def test_feedback_fast_golden(self) -> None:
        msg = SetEdgeColorMessage()
        msg.apply_fast_blinking_feedback_color = True
        msg.color_idx = 2
        assert msg.data_to_binary() == bytes([0xD4, 0x88, 0x00, 0x22])

    def test_turn_off_ambient_left_edge_signum_parity(self) -> None:
        """Turn-off applies background to the selected edge with default palette."""
        msg = SetEdgeColorMessage()
        msg.turn_off = True
        msg.apply_background_color = True
        msg.apply_to_left_edge = True
        assert msg.data_to_binary() == bytes([0xD4, 0x01, 0x01, 0x00])

    def test_turn_off_feedback_continuous(self) -> None:
        msg = SetEdgeColorMessage()
        msg.turn_off = True
        msg.apply_continuous_feedback_color = True
        assert msg.data_to_binary() == bytes([0xD4, 0x02, 0x00, 0x00])

    def test_all_pages_nibble(self) -> None:
        msg = SetEdgeColorMessage()
        msg.apply_background_color = True
        msg.apply_to_all_pages = True
        msg.color_idx = 3
        assert msg.data_to_binary() == bytes([0xD4, 0x81, 0xF0, 0x23])


class TestSetCustomColorMessageEncoding:
    """D4 DLC=6 palette write."""

    def test_left_ambient_palette_custom_color(self) -> None:
        msg = SetCustomColorMessage()
        msg.palette_idx = 1
        msg.saturation = 100
        msg.red = 0x32
        msg.green = 0xFF
        msg.blue = 0x32
        assert msg.data_to_binary() == bytes([0xD4, 0x01, 0x64, 0x32, 0xFF, 0x32])
