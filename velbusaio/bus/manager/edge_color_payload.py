"""Signum Manager EdgeColor property payloads (camelCase keys)."""

from __future__ import annotations

from typing import Any, Literal

from velbusaio.edge_color_palette import AmbientEdge

FeedbackMode = Literal["steady", "slow", "fast"]

_EDGE_FLAGS: dict[AmbientEdge, tuple[str, ...]] = {
    "bottom": ("bottomEdge", "leftEdge", "topEdge", "rightEdge"),
    "left": ("leftEdge", "bottomEdge", "topEdge", "rightEdge"),
    "top": ("topEdge", "bottomEdge", "leftEdge", "rightEdge"),
    "right": ("rightEdge", "bottomEdge", "leftEdge", "topEdge"),
}


def _base_rgb(
    red: int, green: int, blue: int, brightness: int, *, turn_off: bool = False
) -> dict[str, Any]:
    return {
        "red": int(red),
        "green": int(green),
        "blue": int(blue),
        "brightness": int(brightness),
        "turnOff": turn_off,
        "blinking": False,
        "background": False,
        "continuousFeedback": False,
        "slowBlinkingFeedback": False,
        "fastBlinkingFeedback": False,
        "bottomEdge": False,
        "leftEdge": False,
        "topEdge": False,
        "rightEdge": False,
        "page2": False,
        "page3": False,
        "page4": False,
        "page5": False,
        "page6": False,
        "page7": False,
        "page8": False,
        "allPages": False,
    }


def ambient_payload(
    edge: AmbientEdge,
    red: int,
    green: int,
    blue: int,
    brightness: int,
    *,
    turn_off: bool = False,
) -> dict[str, Any]:
    """Build inner dict for EdgeColorBg* module properties."""
    payload = _base_rgb(red, green, blue, brightness, turn_off=turn_off)
    flag = _EDGE_FLAGS[edge][0]
    payload[flag] = True
    return payload


def feedback_payload(
    mode: FeedbackMode,
    red: int,
    green: int,
    blue: int,
    brightness: int,
    *,
    turn_off: bool = False,
) -> dict[str, Any]:
    """Build inner dict for EdgeColorFeedback channel property."""
    payload = _base_rgb(red, green, blue, brightness, turn_off=turn_off)
    if mode == "steady":
        payload["continuousFeedback"] = True
    elif mode == "slow":
        payload["slowBlinkingFeedback"] = True
    else:
        payload["fastBlinkingFeedback"] = True
    return payload
