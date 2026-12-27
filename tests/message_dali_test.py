"""Unit tests for the DALI and edge-lighting message classes.

A couple of these modules (``edge_set_custom_color`` and
``sensor_settings_request``) register command codes that collide with the
command codes used by live modules.  They are never imported during normal
operation, so importing them here against the global command registry would
raise a double-registration error.  Those two classes are therefore exercised
against a throw-away registry via the ``_fresh_registry`` fixture.
"""

from __future__ import annotations

import importlib
import json
import sys

import pytest

import velbusaio.command_registry as cr
from velbusaio.const import PRIORITY_LOW
from velbusaio.message import ParserError
import velbusaio.messages  # noqa: F401  # ensure the package is registered in the real registry
from velbusaio.messages import DaliModuleStatusMessage
from velbusaio.messages.dali_device_settings import (
    DaliDeviceSetting,
    DaliDeviceSettingMsg,
    DeviceType,
    DeviceTypeMsg,
    MemberOfGroupMsg,
)
from velbusaio.messages.dali_device_settings_request import (
    DaliDeviceSettingsRequest,
    DataSource,
)
from velbusaio.messages.edge_set_color import (
    CustomColorPriority,
    SetCustomColorMessage,
    SetEdgeColorMessage,
)


class TestDaliDeviceSettingMsg:
    """Tests for DaliDeviceSettingMsg."""

    def test_populate_unknown_subtype_keeps_bytes(self):
        """Test Populate unknown subtype keeps bytes."""
        msg = DaliDeviceSettingMsg()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x01, 0x00, 0xAB]))
        assert msg.channel == 1
        assert msg.data == bytes([0xAB])
        assert msg.to_json_basic()["data"] == "ab"

    def test_populate_device_type(self):
        """Test Populate device type."""
        msg = DaliDeviceSettingMsg()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x01, 0x19, 0x06]))
        assert isinstance(msg.data, DeviceTypeMsg)
        assert msg.data.device_type == DeviceType.LedModule
        assert msg.to_json_basic()["data"]["device_type"] == "LedModule"

    @pytest.mark.parametrize(
        ("raw", "device_type"),
        [
            (127, DeviceType.DevicePresent),
            (254, DeviceType.AddressConflict),
            (255, DeviceType.NoDevicePresent),
        ],
    )
    def test_populate_device_presence(self, raw, device_type):
        """Test the device presence values of the protocol."""
        msg = DaliDeviceSettingMsg()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x01, 0x19, raw]))
        assert isinstance(msg.data, DeviceTypeMsg)
        assert msg.data.device_type == device_type

    def test_populate_member_of_group(self):
        """Test Populate member of group."""
        msg = DaliDeviceSettingMsg()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x01, 0x15, 0x03, 0x00]))
        assert isinstance(msg.data, MemberOfGroupMsg)
        assert msg.data.member_of_groups == [0, 1]


class TestDeviceTypeMsg:
    """Tests for the DeviceTypeMsg sub-message."""

    def test_from_data(self):
        """Test From data."""
        sub = DeviceTypeMsg.from_data(bytes([0x06]))
        assert sub.device_type == DeviceType.LedModule

    def test_from_data_invalid_length(self):
        """Test From data invalid length."""
        with pytest.raises(ValueError):
            DeviceTypeMsg.from_data(bytes([0x06, 0x00]))

    def test_to_data(self):
        """Test To data."""
        sub = DeviceTypeMsg(device_type=DeviceType.LedModule)
        assert sub.to_data() == bytes([0x06])


class TestMemberOfGroupMsg:
    """Tests for the MemberOfGroupMsg sub-message."""

    def test_round_trip(self):
        """Test Round trip."""
        sub = MemberOfGroupMsg.from_data(bytes([0x03, 0x00]))
        assert sub.member_of_groups == [0, 1]
        assert sub.to_data() == bytes([0x03, 0x00])

    def test_from_data_invalid_length(self):
        """Test From data invalid length."""
        with pytest.raises(ValueError):
            MemberOfGroupMsg.from_data(bytes([0x03]))


class TestDaliDeviceSettingsRequest:
    """Tests for DaliDeviceSettingsRequest."""

    def test_populate_without_settings(self):
        """Test Populate without settings."""
        msg = DaliDeviceSettingsRequest()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x05, 0x00]))
        assert msg.channel == 5
        assert msg.data_source == DataSource.FromMemory
        assert msg.settings is None

    def test_populate_with_settings(self):
        """Test Populate with settings."""
        msg = DaliDeviceSettingsRequest()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x05, 0x00, 0x19]))
        assert msg.settings == 0x19

    def test_data_to_binary_all(self):
        """Test Data to binary all."""
        msg = DaliDeviceSettingsRequest()
        msg.channel = 5
        msg.settings = None
        assert msg.data_to_binary() == bytes([0xE7, 5, 0])

    def test_data_to_binary_with_setting(self):
        """Test Data to binary with setting."""
        msg = DaliDeviceSettingsRequest()
        msg.channel = 5
        msg.settings = DaliDeviceSetting.DeviceType
        assert msg.data_to_binary() == bytes([0xE7, 5, 0, 25])


class TestDaliModuleStatusMessage:
    """Tests for DaliModuleStatusMessage (command 0xEE)."""

    def test_populate_live_part1(self):
        """Parse a live captured VMBDALI-20 Part 1 frame and check all fields."""
        raw = bytes([0xEE, 0x01, 0x00, 0x00, 0x03, 0x00, 0xD5, 0x13])
        msg = DaliModuleStatusMessage()
        msg.populate(PRIORITY_LOW, 0x10, False, raw[1:])

        assert msg.part == 1
        assert msg.channels_on == []
        assert msg.channels_off == list(range(1, 17))
        assert msg.groups_on == [0, 1]
        assert msg.groups_off == list(range(2, 16))
        assert msg.selected_program == 1
        assert msg.selected_program_str == "summer"
        assert msg.clock_alarm1_on is True
        assert msg.clock_alarm1_global is False
        assert msg.clock_alarm2_on is True
        assert msg.clock_alarm2_global is False
        assert msg.sunrise_enabled is True
        assert msg.sunset_enabled is True
        assert msg.dali_psu_enabled is True
        assert msg.dali_bus_voltage_ok is True
        assert msg.dali_config_in_progress is False
        assert msg.dali_test_mode is False
        assert msg.substitute_last_active_level is True

    def test_populate_live_part2(self):
        """Parse a live captured VMBDALI-20 Part 2 frame and check all fields."""
        raw = bytes([0xEE, 0x02, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00])
        msg = DaliModuleStatusMessage()
        msg.populate(PRIORITY_LOW, 0x10, False, raw[1:])

        assert msg.part == 2
        assert msg.channels_on == [25]
        assert msg.channels_off == [ch for ch in range(17, 65) if ch != 25]
        assert msg.groups_on == []
        assert msg.groups_off == []
        assert msg.selected_program == 0
        assert msg.selected_program_str == "none"
        assert msg.clock_alarm1_on is False
        assert msg.clock_alarm1_global is False
        assert msg.clock_alarm2_on is False
        assert msg.clock_alarm2_global is False
        assert msg.sunrise_enabled is False
        assert msg.sunset_enabled is False
        assert msg.dali_psu_enabled is False
        assert msg.dali_bus_voltage_ok is False
        assert msg.dali_config_in_progress is False
        assert msg.dali_test_mode is False
        assert msg.substitute_last_active_level is False

    def test_bit_positions_part1(self):
        """Verify boundary bit positions A0/A7/A8/A15, G0/G7/G8/G15, and all flags."""
        raw = bytes([0xEE, 0x01, 0x81, 0x81, 0x81, 0x81, 0x2B, 0x0C])
        msg = DaliModuleStatusMessage()
        msg.populate(PRIORITY_LOW, 0x10, False, raw[1:])

        assert msg.channels_on == [1, 8, 9, 16]
        assert msg.channels_off == [
            ch for ch in range(1, 17) if ch not in {1, 8, 9, 16}
        ]
        assert msg.groups_on == [0, 7, 8, 15]
        assert msg.groups_off == [g for g in range(16) if g not in {0, 7, 8, 15}]
        assert msg.selected_program == 3
        assert msg.selected_program_str == "holiday"
        assert msg.clock_alarm1_on is False
        assert msg.clock_alarm1_global is True
        assert msg.clock_alarm2_on is False
        assert msg.clock_alarm2_global is True
        assert msg.sunrise_enabled is False
        assert msg.sunset_enabled is False
        assert msg.dali_psu_enabled is False
        assert msg.dali_bus_voltage_ok is False
        assert msg.dali_config_in_progress is True
        assert msg.dali_test_mode is True
        assert msg.substitute_last_active_level is False

    def test_bit_positions_part2(self):
        """Verify boundary bit positions across all 6 bytes of Part 2 (A16..A63)."""
        raw = bytes([0xEE, 0x02, 0x81, 0x01, 0x01, 0x01, 0x01, 0x81])
        msg = DaliModuleStatusMessage()
        msg.populate(PRIORITY_LOW, 0x10, False, raw[1:])

        expected_on = [17, 24, 25, 33, 41, 49, 57, 64]
        assert msg.channels_on == expected_on
        assert msg.channels_off == [ch for ch in range(17, 65) if ch not in expected_on]

    @pytest.mark.parametrize(
        ("program_bits", "expected_str"),
        [(0, "none"), (1, "summer"), (2, "winter"), (3, "holiday")],
    )
    def test_selected_program_values(self, program_bits, expected_str):
        """Verify all four program selection values."""
        msg = DaliModuleStatusMessage()
        msg.populate(PRIORITY_LOW, 0x10, False, bytes([1, 0, 0, 0, 0, program_bits, 0]))
        assert msg.selected_program == program_bits
        assert msg.selected_program_str == expected_str

    def test_unexpected_part_does_not_crash_and_resets_fields(self):
        """Unexpected part numbers leave derived fields empty without raising."""
        msg = DaliModuleStatusMessage()
        msg.populate(
            PRIORITY_LOW, 0x10, False, bytes([0x01, 0x01, 0x00, 0x03, 0x00, 0xD5, 0x13])
        )
        assert msg.channels_on == [1]

        msg.populate(
            PRIORITY_LOW, 0x10, False, bytes([0x03, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])
        )
        assert msg.part == 3
        assert msg.channels_on == []
        assert msg.channels_off == []
        assert msg.groups_on == []
        assert msg.groups_off == []
        assert msg.selected_program == 0
        assert msg.selected_program_str == "none"
        assert msg.dali_psu_enabled is False

    def test_data_to_binary_not_implemented(self):
        """Receive-only status message does not implement data_to_binary."""
        msg = DaliModuleStatusMessage()
        with pytest.raises(NotImplementedError):
            msg.data_to_binary()

    def test_short_payload_raises_parser_error(self):
        """Payloads shorter than 7 bytes raise ParserError."""
        msg = DaliModuleStatusMessage()
        with pytest.raises(ParserError):
            msg.populate(PRIORITY_LOW, 0x10, False, bytes([0x01, 0x00, 0x00]))

    def test_to_json(self):
        """Message serializes cleanly to JSON."""
        msg = DaliModuleStatusMessage()
        msg.populate(
            PRIORITY_LOW, 0x10, False, bytes([0x01, 0x01, 0x00, 0x03, 0x00, 0xD5, 0x13])
        )
        decoded = json.loads(msg.to_json())
        assert decoded["name"] == "DaliModuleStatusMessage"
        assert decoded["part"] == 1
        assert decoded["channels_on"] == [1]
        assert decoded["groups_on"] == [0, 1]
        assert decoded["selected_program_str"] == "summer"


class TestSetEdgeColorMessage:
    """Tests for SetEdgeColorMessage."""

    def test_populate(self):
        """Test Populate."""
        msg = SetEdgeColorMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x81, 0x0F, 0x1F]))
        assert msg.apply_background_color is True
        assert msg.custom_color_palette is True
        assert msg.apply_to_left_edge is True
        assert msg.apply_to_bottom_edge is True
        assert msg.color_idx == 31
        assert msg.apply_to_all_pages is False
        assert msg.apply_to_page is None
        assert msg.turn_off is False

    def test_populate_pages_feedback_and_turn_off(self):
        """Test declarative parsing of feedback, page nibble, blinking, and turn_off."""
        msg = SetEdgeColorMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x8E, 0x25, 0x83]))
        assert msg.apply_continuous_feedback_color is True
        assert msg.apply_slow_blinking_feedback_color is True
        assert msg.apply_fast_blinking_feedback_color is True
        assert msg.apply_to_page == 3
        assert msg.apply_to_all_pages is False
        assert msg.background_blinking is True
        assert msg.color_idx == 3

        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x00, 0xF0, 0x00]))
        assert msg.apply_to_all_pages is True
        assert msg.apply_to_page is None
        assert msg.turn_off is True

    def test_data_to_binary_defaults(self):
        """Test Data to binary defaults."""
        msg = SetEdgeColorMessage()
        assert msg.custom_color_priority == CustomColorPriority.LOW_PRIORITY
        assert msg.data_to_binary() == bytes([0xD4, 0x80, 0x00, 0x20])


class TestSetCustomColorMessage:
    """Tests for SetCustomColorMessage."""

    def test_populate(self):
        """Test declarative populate for SetCustomColorMessage."""
        msg = SetCustomColorMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x03, 0x80 | 100, 10, 20, 30]))
        assert msg.palette_idx == 3
        assert msg.white_mode is True
        assert msg.saturation == 100
        assert (msg.red, msg.green, msg.blue) == (10, 20, 30)

    def test_data_to_binary_defaults(self):
        """Test Data to binary defaults."""
        msg = SetCustomColorMessage()
        assert msg.data_to_binary() == bytes([0xD4, 0x00, 127, 0x00, 0x00, 0x00])

    def test_data_to_binary_rgb(self):
        """Test Data to binary rgb."""
        msg = SetCustomColorMessage()
        msg.palette_idx = 3
        msg.white_mode = True
        msg.saturation = 100
        msg.red = 10
        msg.green = 20
        msg.blue = 30
        assert msg.data_to_binary() == bytes([0xD4, 3, 0x80 | 100, 10, 20, 30])


@pytest.fixture
def _fresh_registry():
    """Swap in a throw-away command registry for colliding, dead modules."""
    orig = cr.commandRegistry
    cr.commandRegistry = cr.CommandRegistry(cr.MODULE_DIRECTORY)
    try:
        yield
    finally:
        cr.commandRegistry = orig
        for name in (
            "velbusaio.messages.edge_set_custom_color",
            "velbusaio.messages.sensor_settings_request",
        ):
            sys.modules.pop(name, None)


def _reimport(module_name):
    """Force the module body (and its @register) to run against the current registry."""
    sys.modules.pop(module_name, None)
    return importlib.import_module(module_name)


@pytest.mark.usefixtures("_fresh_registry")
class TestEdgeSetCustomColor:
    """Tests for EdgeSetCustomColor (isolated registry)."""

    def test_populate(self):
        """Test Populate."""
        mod = _reimport("velbusaio.messages.edge_set_custom_color")
        msg = mod.EdgeSetCustomColor()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x05, 0x81, 0x0A, 0x0B, 0x0C]))
        assert msg.pallet == 5
        assert msg.rgb is True
        assert msg.saturation == 1
        assert (msg.red, msg.green, msg.blue) == (0x0A, 0x0B, 0x0C)

    def test_data_to_binary(self):
        """Test Data to binary."""
        mod = _reimport("velbusaio.messages.edge_set_custom_color")
        msg = mod.EdgeSetCustomColor()
        msg.pallet = 5
        msg.rgb = True
        msg.saturation = 1
        msg.red, msg.green, msg.blue = 0x0A, 0x0B, 0x0C
        assert msg.data_to_binary() == bytes([0xD4, 5, 0x81, 0x0A, 0x0B, 0x0C])


@pytest.mark.usefixtures("_fresh_registry")
class TestSensorSettingsRequestMessage:
    """Tests for SensorSettingsRequestMessage (isolated registry)."""

    def test_defaults(self):
        """Test Defaults."""
        mod = _reimport("velbusaio.messages.sensor_settings_request")
        msg = mod.SensorSettingsRequestMessage(0x01)
        assert msg.rtr is True
        assert msg.priority == PRIORITY_LOW

    def test_data_to_binary(self):
        """Test Data to binary."""
        mod = _reimport("velbusaio.messages.sensor_settings_request")
        msg = mod.SensorSettingsRequestMessage(0x01)
        assert msg.data_to_binary() == bytes([])
