"""Tests for property unique_id keys."""

from unittest.mock import MagicMock

from velbusaio.properties import PSUCurrent, PSUPower


def test_property_key_uses_module_spec_key() -> None:
    """Multiple properties of the same type must not share a unique_id suffix."""
    module = MagicMock()
    writer = MagicMock()
    first = PSUCurrent(
        module, "Power Supply 1 Current", writer, property_key="psu_current_1"
    )
    second = PSUCurrent(
        module, "Power Supply 2 Current", writer, property_key="psu_current_2"
    )
    assert first.get_property_key() == "psu_current_1"
    assert second.get_property_key() == "psu_current_2"


def test_property_key_falls_back_to_class_name() -> None:
    """Properties constructed without a spec key keep the class name."""
    module = MagicMock()
    writer = MagicMock()
    prop = PSUPower(module, "Power Supply 1 Power", writer)
    assert prop.get_property_key() == "PSUPower"
