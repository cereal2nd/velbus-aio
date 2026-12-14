"""Helper functions."""

from __future__ import annotations

import importlib.resources
import json
import os
from pathlib import Path
import re
from typing import Any, Final

from velbusaio.const import CACHEDIR

# SelectedProgram — module-spec key, property class, and HA integration translation_key
# for entity-registry unique_id migration (legacy entries used original_name "Program").
SELECT_PROGRAM_TRANSLATION_KEY: Final = "select_program"
SELECT_PROGRAM_SPEC_KEY: Final = "selected_program"
SELECT_PROGRAM_CLASS_SUFFIX: Final = "SelectedProgram"
# Home Assistant once stored the translated select label as original_name.
SELECT_PROGRAM_LEGACY_ORIGINAL_NAMES: Final = ("Program",)


def _apply_selected_program_migration_aliases(
    mapping: dict[str, str], *, spec_key: bool
) -> None:
    """Add SelectedProgram names that never appeared in module-spec JSON."""
    value = SELECT_PROGRAM_SPEC_KEY if spec_key else SELECT_PROGRAM_CLASS_SUFFIX
    for name in SELECT_PROGRAM_LEGACY_ORIGINAL_NAMES:
        mapping.setdefault(name, value)


def keys_exists(element: dict[str, Any], *keys: Any) -> Any:
    """Check if *keys (nested) exists in `element` (dict)."""
    if not isinstance(element, dict):
        raise TypeError("keys_exists() expects dict as first argument.")
    if len(keys) == 0:
        raise AttributeError("keys_exists() expects at least two arguments, one given.")

    _element: Any = element
    for key in keys:
        _element = _element.get(key)
        if _element is None:
            return False
    return _element


def h2(inp: int) -> str:
    """Format as hex uppercase."""
    return format(inp, "02x").upper()


def handle_match(
    match_dict: dict[str, dict[str, dict[str, Any]]], data: int
) -> dict[int, dict[str, Any]]:
    """Handle memory match from the module data."""
    match_result = {}
    binary_data = f"{int(data):08b}"
    for num, match_data in match_dict.items():
        tmp = {}
        for match, res in match_data.items():
            if re.fullmatch(match[1:], binary_data):
                res2 = res.copy()
                res2["Data"] = int(data)
                tmp.update(res2)
        match_result[num] = tmp
    result: dict[int, dict[str, Any]] = {}
    for res in match_result.values():
        if "Channel" in res:
            result[int(res["Channel"])] = {}
            if "SubName" in res and "Value" in res and res["Value"] != "PulsePerUnits":
                result[int(res["Channel"])] = {res["SubName"]: res["Value"]}
            else:
                # Very specifick for vmb7in
                # a = bit 0 to 5 = 0 to 63
                # b = a * 100
                multi = (data & 0x3F) * 100
                # c = bit 6 + 7
                #   00 = x1
                #   01 = x2,5
                #   10 = x0.05
                #   11 = x0.01
                # d = b * c
                if data >> 5 == 3:
                    val = multi * 0.01
                elif data >> 5 == 2:
                    val = multi * 0.05
                elif data >> 5 == 1:
                    val = multi * 2.5
                else:
                    val = multi
                result[int(res["Channel"])] = {res["Value"]: val}
    return result


def get_property_spec_key_map() -> dict[str, str]:
    """Return a mapping of property names to module-spec property keys.

    Both the spec key (e.g. ``psu_current_1``) and the display ``Name`` from the
    module spec (e.g. ``Power Supply 1 Current``) map to the same spec key so
    entity-registry migration can resolve ``original_name`` from any velbus-aio era.

    Legacy Home Assistant program selects used ``original_name`` ``Program`` (translated
    label); that alias is included in addition to spec keys such as ``selected_program``.
    """
    spec_path = importlib.resources.files("velbusaio").joinpath("module_spec")
    mapping: dict[str, str] = {}
    for spec_file in spec_path.iterdir():
        if not spec_file.is_file() or not spec_file.name.endswith(".json"):
            continue
        data = json.loads(spec_file.read_text())
        for key, prop_data in data.get("Properties", {}).items():
            for name in (key, prop_data.get("Name", key)):
                mapping.setdefault(name, key)
    _apply_selected_program_migration_aliases(mapping, spec_key=True)
    return mapping


def get_property_key_map() -> dict[str, str]:
    """Return a mapping of every property name ever used to its class name.

    Property.get_name() returned the spec key (e.g. "light_value") before #181 and
    the "Name" field from the module spec (e.g. "Light value") from #181 onwards.
    Both forms may be stored as original_name in the HA entity registry, so both are
    mapped to the class name to keep unique_id migration working for either version.

    Example: {"light_value": "LightValue", "Light value": "LightValue"}
    """
    spec_path = importlib.resources.files("velbusaio").joinpath("module_spec")
    mapping: dict[str, str] = {}
    for spec_file in spec_path.iterdir():
        if not spec_file.is_file() or not spec_file.name.endswith(".json"):
            continue
        data = json.loads(spec_file.read_text())
        for key, prop_data in data.get("Properties", {}).items():
            type_ = prop_data.get("Type")
            if not type_:
                continue
            for name in (key, prop_data.get("Name", key)):
                mapping.setdefault(name, type_)
    _apply_selected_program_migration_aliases(mapping, spec_key=False)
    return mapping


def get_cache_dir() -> str:
    """Put together the default configuration directory based on the OS."""
    data_dir = (
        os.getenv("APPDATA", "") if os.name == "nt" else str(Path("~").expanduser())
    )
    return str(Path(data_dir) / CACHEDIR)
