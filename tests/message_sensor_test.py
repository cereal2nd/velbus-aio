"""Unit tests for sensor and temperature setpoint message classes."""

from __future__ import annotations

import pytest

from velbusaio.const import PRIORITY_LOW
from velbusaio.messages.raw import MeteoRawMessage, SensorRawMessage
from velbusaio.messages.sensor_temperature import SensorTemperatureMessage
from velbusaio.messages.set_temperature import SetTemperatureMessage
from velbusaio.messages.temp_set_cooling import TempSetCoolingMessage
from velbusaio.messages.temp_set_heating import TempSetHeatingMessage


class TestSensorTemperatureMessage:
    """Tests for SensorTemperatureMessage."""

    def test_populate(self):
        """Test Populate."""
        msg = SensorTemperatureMessage()
        msg.populate(
            PRIORITY_LOW, 0x01, False, bytes([0x02, 0x00, 0x01, 0x00, 0x03, 0x00])
        )
        assert msg.getCurTemp() == 1.0
        assert msg.getMinTemp() == 0.5
        assert msg.getMaxTemp() == 1.5

    # The protocol manuals print 63.5 for 7F E0 and -0.5 for FE 00. Both are
    # misprints: they do not fit the documented two's complement format.
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ([0x7F, 0xE0], 63.9375),
            ([0xFF, 0xE0], -0.0625),
            ([0xFF, 0xFF], -0.0625),
            ([0xFF, 0x60], -0.3125),
            ([0xFF, 0x00], -0.5),
            ([0xFE, 0x00], -1.0),
            ([0xF6, 0x00], -5.0),
            ([0x92, 0x00], -55.0),
            ([0x92, 0x1F], -55.0),
            ([0x80, 0x00], -64.0),
        ],
    )
    def test_populate_signed(self, raw, expected):
        """Test Populate with the highest value and values below zero."""
        msg = SensorTemperatureMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes(raw * 3))
        assert msg.getCurTemp() == expected
        assert msg.getMinTemp() == expected
        assert msg.getMaxTemp() == expected


class TestMeteoRawMessage:
    """Tests for MeteoRawMessage."""

    def test_populate(self):
        """Test Populate."""
        msg = MeteoRawMessage()
        msg.populate(
            PRIORITY_LOW, 0x01, False, bytes([0x00, 0x0C, 0x04, 0xB0, 0x00, 0x7B])
        )
        assert msg.rain == 1.2
        assert msg.light == 1200
        assert msg.wind == 12.3

    def test_populate_full_range(self):
        """Test Populate uses all 16 bits of each value."""
        msg = MeteoRawMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0xFF] * 6))
        assert msg.rain == 6553.5
        assert msg.light == 65535
        assert msg.wind == 6553.5


class TestSensorRawMessage:
    """Tests for SensorRawMessage."""

    def test_populate_millivolt(self):
        """Test Populate millivolt."""
        msg = SensorRawMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x01, 0x00, 0x00, 0x00, 0x64]))
        assert msg.sensor == 1
        assert msg.mode == 0
        assert msg.value == 25.0
        assert msg.unit == "mV"

    def test_populate_microamp(self):
        """Test Populate microamp."""
        msg = SensorRawMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x02, 0x01, 0x00, 0x00, 0x0A]))
        assert msg.value == 50
        assert msg.unit == "µA"

    def test_populate_ohm_microsiemens_and_unknown_mode(self):
        """Test Populate ohm, microsiemens, and unknown mode resets unit."""
        msg = SensorRawMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x03, 0x02, 0x00, 0x00, 0x08]))
        assert msg.value == 2.0
        assert msg.unit == "ohm"

        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x04, 0x03, 0x00, 0x00, 0x08]))
        assert msg.value == 4.0
        assert msg.unit == "µS"

        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x05, 0x09, 0x00, 0x00, 0x08]))
        assert msg.value == 8
        assert msg.unit is None


class TestSetTemperatureMessage:
    """Tests for SetTemperatureMessage."""

    def test_populate(self):
        """Test Populate."""
        msg = SetTemperatureMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x00, 0x0A]))
        assert msg.temp_type == 0
        assert msg.temp == 5.0

    def test_populate_negative(self):
        """Test Populate with a negative temperature (two's complement)."""
        msg = SetTemperatureMessage()
        msg.populate(PRIORITY_LOW, 0x01, False, bytes([0x00, 0xC0]))
        assert msg.temp == -32.0

    def test_data_to_binary(self):
        """Test Data to binary."""
        msg = SetTemperatureMessage()
        msg.temp_type = 0
        msg.temp = 20
        assert msg.data_to_binary() == bytes([0xE4, 0, 40])

    def test_data_to_binary_negative(self):
        """Test Data to binary with a negative temperature."""
        msg = SetTemperatureMessage()
        msg.temp_type = 0
        msg.temp = -32
        assert msg.data_to_binary() == bytes([0xE4, 0, 0xC0])


class TestTempSetCoolingMessage:
    """Tests for TempSetCoolingMessage."""

    def test_data_to_binary(self):
        """Test Data to binary."""
        assert TempSetCoolingMessage().data_to_binary() == bytes([0xDF, 0xAA])


class TestTempSetHeatingMessage:
    """Tests for TempSetHeatingMessage."""

    def test_data_to_binary(self):
        """Test Data to binary."""
        assert TempSetHeatingMessage().data_to_binary() == bytes([0xE0, 0xAA])
