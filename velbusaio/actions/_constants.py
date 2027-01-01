"""Shared constants and type aliases for action-table handling."""

from __future__ import annotations

import logging
from typing import Final, Literal

_EMPTY: Final = 0xFF
_SLOT_SIZE_CLASSIC: Final = 6
_SLOT_SIZE_V2: Final = 7
_LOGGER = logging.getLogger("velbus-actions")

Layout = Literal["per_channel", "shared"]
SubjectEncoding = Literal[
    "param4",
    "param3",
    "param3_low3",
    "param2",
    "param2_bitmask",
]
_RELEASE_BIT_ENCODINGS: Final = frozenset({"param4", "param3", "param3_low3"})
