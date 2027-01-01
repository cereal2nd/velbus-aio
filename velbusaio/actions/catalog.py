"""Action catalog loading and channel bit helpers."""

from __future__ import annotations

from collections.abc import Iterable
import importlib.resources
import json
from typing import Any

from velbusaio.actions._constants import _EMPTY
from velbusaio.exceptions import VelbusConfigError

_CATALOG_CACHE: dict[str, dict[str, Any]] = {}


def channel_to_bit(channel: int) -> int:
    """Convert a 1-based channel number to a Velbus channel bit mask."""
    if channel < 1 or channel > 8:
        raise VelbusConfigError(f"Channel must be 1..8, got {channel}")
    return 1 << (channel - 1)


def bit_to_channel(bit: int) -> int | None:
    """Convert a single-bit channel mask to a 1-based channel number."""
    if bit in (0, _EMPTY):
        return None
    if bit.bit_count() != 1:
        return None
    return bit.bit_length()


def load_action_catalog(catalog_id: str) -> dict[str, Any]:
    """Load an action catalog JSON by id (cached)."""
    if catalog_id in _CATALOG_CACHE:
        return _CATALOG_CACHE[catalog_id]
    try:
        with importlib.resources.path(
            "velbusaio", f"action_catalogs/{catalog_id}.json"
        ) as path:
            data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as err:
        raise VelbusConfigError(f"Unknown action catalog '{catalog_id}'") from err
    _CATALOG_CACHE[catalog_id] = data
    return data


def resolve_action_code(catalog_id: str, action: str | int) -> int:
    """Resolve an action key or int code to a numeric action code."""
    if isinstance(action, int):
        return action & 0xFF
    catalog = load_action_catalog(catalog_id)
    actions = catalog.get("actions", {})
    needle = action.strip().lower()
    if needle.isdigit() or (
        len(needle) <= 2 and all(c in "0123456789abcdef" for c in needle)
    ):
        try:
            code = (
                int(needle, 16) if any(c in "abcdef" for c in needle) else int(needle)
            )
            if f"{code:02X}" in actions:
                return code
        except ValueError:
            pass
    for code_hex, meta in actions.items():
        if (
            meta.get("key", "").lower() == needle
            or meta.get("label", "").lower() == needle
        ):
            return int(code_hex, 16)
    raise VelbusConfigError(f"Unknown action '{action}' in catalog '{catalog_id}'")


def action_label(catalog_id: str, code: int) -> str:
    """Return a human-readable label for an action code."""
    catalog = load_action_catalog(catalog_id)
    meta = catalog.get("actions", {}).get(f"{code:02X}")
    if meta:
        return str(meta.get("label", f"0x{code:02X}"))
    return f"0x{code:02X}"


def iter_action_options(catalog_id: str = "relay_classic") -> Iterable[dict[str, Any]]:
    """Yield catalog action metadata for UI option lists."""
    catalog = load_action_catalog(catalog_id)
    for code_hex, meta in catalog.get("actions", {}).items():
        yield {
            "code": int(code_hex, 16),
            "code_hex": code_hex,
            "key": meta.get("key"),
            "label": meta.get("label"),
            "times": meta.get("times", 0),
            "time_labels": meta.get("time_labels", []),
        }
