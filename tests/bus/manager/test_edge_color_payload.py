"""Tests for Signum EdgeColor REST payload builder."""

from velbusaio.bus.manager.edge_color_payload import ambient_payload, feedback_payload


def test_ambient_left_payload_flags() -> None:
    payload = ambient_payload("left", 10, 20, 30, 64)
    assert payload["leftEdge"] is True
    assert payload["bottomEdge"] is False
    assert payload["continuousFeedback"] is False
    assert payload["brightness"] == 64


def test_feedback_steady_payload() -> None:
    payload = feedback_payload("steady", 1, 2, 3, 32)
    assert payload["continuousFeedback"] is True
    assert payload["slowBlinkingFeedback"] is False
    assert payload["fastBlinkingFeedback"] is False
