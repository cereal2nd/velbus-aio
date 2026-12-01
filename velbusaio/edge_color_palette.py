"""Signum-compatible custom palette indices for edge-lit D4 commands."""

from __future__ import annotations

from typing import Literal

AmbientEdge = Literal["bottom", "left", "top", "right"]

# Signum CustomPaletteIndexes: bottom=0 .. right=3
AMBIENT_PALETTE_INDEX: dict[AmbientEdge, int] = {
    "bottom": 0,
    "left": 1,
    "top": 2,
    "right": 3,
}

MANAGER_AMBIENT_PROPERTY: dict[AmbientEdge, str] = {
    "bottom": "EdgeColorBgBottom",
    "left": "EdgeColorBgLeft",
    "top": "EdgeColorBgTop",
    "right": "EdgeColorBgRight",
}

MANAGER_FEEDBACK_PROPERTY = "EdgeColorFeedback"


def feedback_palette_index(button_channel: int) -> int:
    """Palette slot for feedback on button channel N (spec channel number)."""
    return button_channel - 1
