"""Tests for edge-lit channel and property helpers."""

import pytest

from velbusaio.channels.edgelit import EdgeLitAmbient, EdgeLitFeedbackSteady
from velbusaio.messages.edge_set_color import SetCustomColorMessage, SetEdgeColorMessage


class TestEdgeLitAmbientRaw:
    @pytest.mark.asyncio
    async def test_apply_rgb_bottom_palette_zero(self, mock_module, mock_writer):
        mock_module.manager_transport_active.return_value = False
        ambient = EdgeLitAmbient(
            mock_module, "Ambient bottom", mock_writer, edge="bottom"
        )
        await ambient.apply_rgb(255, 0, 0, 254)
        assert mock_writer.call_count == 2
        palette_msg = mock_writer.call_args_list[0][0][0]
        assert isinstance(palette_msg, SetCustomColorMessage)
        assert palette_msg.palette_idx == 0
        apply_msg = mock_writer.call_args_list[1][0][0]
        assert isinstance(apply_msg, SetEdgeColorMessage)
        assert apply_msg.apply_to_bottom_edge is True
        assert apply_msg.color_idx == 0

    @pytest.mark.asyncio
    async def test_turn_off_left_sends_signum_style_packet(
        self, mock_module, mock_writer
    ):
        """Turn-off must target the edge (not broadcast D4 00 00 00)."""
        mock_module.manager_transport_active.return_value = False
        ambient = EdgeLitAmbient(mock_module, "Ambient left", mock_writer, edge="left")
        await ambient.apply_rgb(10, 20, 30, 0, turn_off=True)
        apply_msg = mock_writer.call_args_list[0][0][0]
        assert isinstance(apply_msg, SetEdgeColorMessage)
        assert apply_msg.data_to_binary() == bytes([0xD4, 0x01, 0x01, 0x00])

    @pytest.mark.asyncio
    async def test_apply_rgb_notifies_listeners(self, mock_module, mock_writer):
        mock_module.manager_transport_active.return_value = False
        ambient = EdgeLitAmbient(
            mock_module, "Ambient bottom", mock_writer, edge="bottom"
        )
        updates: list[int] = []

        async def _on_update() -> None:
            updates.append(1)

        ambient.on_status_update(_on_update)
        await ambient.apply_rgb(10, 20, 30, 128)
        assert updates == [1]


class TestEdgeLitFeedbackRaw:
    @pytest.mark.asyncio
    async def test_feedback_channel_two_palette_one(self, mock_module, mock_writer):
        mock_module.manager_transport_active.return_value = False
        feedback = EdgeLitFeedbackSteady(
            mock_module, 1, "Feedback", mock_writer, button_channel=2
        )
        await feedback.apply_rgb(0, 255, 0, 200, activate=True)
        assert mock_writer.call_count == 3
        palette_msg = mock_writer.call_args_list[0][0][0]
        assert palette_msg.palette_idx == 1
        apply_msg = mock_writer.call_args_list[1][0][0]
        assert apply_msg.apply_continuous_feedback_color is True
