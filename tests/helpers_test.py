"""Tests for helper functions."""

from velbusaio.helpers import (
    SELECT_PROGRAM_CLASS_SUFFIX,
    SELECT_PROGRAM_SPEC_KEY,
    SELECT_PROGRAM_TRANSLATION_KEY,
    get_property_key_map,
    get_property_spec_key_map,
)


def test_select_program_migration_constants() -> None:
    """SelectedProgram migration constants match module spec and HA integration."""
    assert SELECT_PROGRAM_SPEC_KEY == "selected_program"
    assert SELECT_PROGRAM_CLASS_SUFFIX == "SelectedProgram"
    assert SELECT_PROGRAM_TRANSLATION_KEY == "select_program"


def test_get_property_key_map_known_entries() -> None:
    """Test that get_property_key_map returns known display name entries."""
    mapping = get_property_key_map()
    assert isinstance(mapping, dict)
    assert mapping.get("Selected program") == "SelectedProgram"
    assert mapping.get("Memo Text") == "MemoText"


def test_get_property_key_map_includes_spec_keys_and_display_names() -> None:
    """Test that both the spec key and the display name map to the class name.

    original_name may be the spec key (velbus-aio < 2026.4.1) or the display name
    (>= 2026.4.1, #181), so both forms must resolve to the same class name.
    """
    mapping = get_property_key_map()
    assert isinstance(mapping, dict)
    assert len(mapping) > 0
    assert mapping.get("selected_program") == "SelectedProgram"
    assert mapping.get("Selected program") == "SelectedProgram"


def test_get_property_spec_key_map_psu_entries() -> None:
    """Test that PSU display names resolve to distinct module-spec keys."""
    mapping = get_property_spec_key_map()
    assert mapping.get("psu_current_1") == "psu_current_1"
    assert mapping.get("Power Supply 1 Current") == "psu_current_1"
    assert mapping.get("Power Supply 2 Current") == "psu_current_2"
    assert mapping.get("Power Supply Output Current") == "psu_current_out"


def test_property_migration_maps_legacy_program_select() -> None:
    """Legacy HA program selects used original_name Program (translated label)."""
    assert get_property_spec_key_map().get("Program") == "selected_program"
    assert get_property_key_map().get("Program") == "SelectedProgram"
