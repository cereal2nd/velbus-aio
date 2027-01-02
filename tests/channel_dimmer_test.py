"""Test cases for the Dimmer channel class"""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from velbusaio.channels import Dimmer
from velbusaio.channels.dimmer import (
    dali_percent_to_raw,
    dali_raw_to_percent,
    dali_raw_to_percent_float,
    normalize_brightness_percent,
)
from velbusaio.command_effects import SetBrightness


class TestDimmer:
    """Test cases for the Dimmer channel class."""

    def test_init_default_scale(self, mock_module, mock_writer):
        """Test dimmer initialization with default scale."""
        dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
        assert dimmer.slider_scale == 100

    def test_init_custom_scale(self, mock_module, mock_writer):
        """Test dimmer initialization with custom scale."""
        dimmer = Dimmer(
            mock_module, 1, "Dimmer", False, True, mock_writer, 0x01, slider_scale=254
        )
        assert dimmer.slider_scale == 254
        assert dimmer.logarithmic is False

    def test_init_logarithmic(self, mock_module, mock_writer):
        """Test dimmer initialization with DALI logarithmic curve."""
        dimmer = Dimmer(
            mock_module,
            1,
            "DALI Dimmer",
            False,
            True,
            mock_writer,
            0x01,
            slider_scale=254,
            logarithmic=True,
        )
        assert dimmer.slider_scale == 254
        assert dimmer.logarithmic is True

    def test_get_categories(self, mock_module, mock_writer):
        """Test dimmer categories."""
        dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
        assert dimmer.get_categories() == ["light"]

    @pytest.mark.asyncio
    async def test_is_on_when_on(self, mock_module, mock_writer):
        """Test checking if dimmer is on."""
        dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
        await dimmer.update({"state": 50})
        assert dimmer.is_on()

    @pytest.mark.asyncio
    async def test_is_on_when_off(self, mock_module, mock_writer):
        """Test checking if dimmer is off."""
        dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
        await dimmer.update({"state": 0})
        assert not dimmer.is_on()

    @pytest.mark.asyncio
    async def test_get_dimmer_state(self, mock_module, mock_writer):
        """Test getting dimmer state as percentage."""
        dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
        await dimmer.update({"state": 50})
        assert dimmer.get_dimmer_state() == 50

    @pytest.mark.asyncio
    async def test_get_dimmer_state_with_custom_scale(self, mock_module, mock_writer):
        """Test getting dimmer state with custom scale."""
        dimmer = Dimmer(
            mock_module, 1, "Dimmer", False, True, mock_writer, 0x01, slider_scale=254
        )
        await dimmer.update({"state": 127})
        assert dimmer.get_dimmer_state() == 50

    @pytest.mark.asyncio
    async def test_set_dimmer_state(self, mock_module, mock_writer):
        """Test setting dimmer state."""
        with patch("velbusaio.channels.commandRegistry") as mock_registry:
            mock_msg_class = Mock()
            mock_registry.get_command.return_value = mock_msg_class
            mock_msg = Mock()
            mock_msg_class.return_value = mock_msg

            dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
            await dimmer.set_dimmer_state(75, transitiontime=5)

            mock_registry.get_command.assert_called_once_with(0x07, 0x01)
            assert mock_msg.dimmer_state == 75
            assert mock_msg.dimmer_transitiontime == 5
            mock_writer.assert_called_once()

    @pytest.mark.asyncio
    async def test_restore_dimmer_state(self, mock_module, mock_writer):
        """Test restoring dimmer to last known state."""
        with patch("velbusaio.channels.commandRegistry") as mock_registry:
            mock_msg_class = Mock()
            mock_registry.get_command.return_value = mock_msg_class
            mock_msg = Mock()
            mock_msg_class.return_value = mock_msg

            dimmer = Dimmer(mock_module, 1, "Dimmer", False, True, mock_writer, 0x01)
            await dimmer.restore_dimmer_state(transitiontime=3)

            mock_registry.get_command.assert_called_once_with(0x11, 0x01)
            assert mock_msg.dimmer_transitiontime == 3
            mock_writer.assert_called_once()

    @pytest.mark.asyncio
    async def test_restore_dimmer_state_slider_scale_254(
        self, mock_module, mock_writer
    ):
        """Test restoring on -20 dimmers uses unchanged fade trailing bytes."""
        with patch("velbusaio.channels.commandRegistry") as mock_registry:
            mock_msg_class = Mock()
            mock_registry.get_command.return_value = mock_msg_class
            mock_msg = Mock()
            mock_msg_class.return_value = mock_msg
            mock_module.get_type.return_value = 0x06

            dimmer = Dimmer(
                mock_module,
                1,
                "Dimmer",
                False,
                True,
                mock_writer,
                0xCE,
                slider_scale=254,
            )
            await dimmer.restore_dimmer_state(transitiontime=0)

            assert mock_msg.dimmer_transitiontime == 0x00FF
            mock_writer.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_dimmer_state_slider_scale_254_rounds(
        self, mock_module, mock_writer
    ):
        """Test 20% on a 0-254 dimmer is sent as raw 51 (50.8), not 50."""
        with patch("velbusaio.channels.commandRegistry") as mock_registry:
            mock_msg_class = Mock()
            mock_registry.get_command.return_value = mock_msg_class
            mock_msg = Mock()
            mock_msg_class.return_value = mock_msg

            dimmer = Dimmer(
                mock_module,
                1,
                "Dimmer",
                False,
                True,
                mock_writer,
                0x01,
                slider_scale=254,
            )
            await dimmer.set_dimmer_state(20)

            assert mock_msg.dimmer_state == 51

    @pytest.mark.asyncio
    async def test_get_dimmer_state_slider_scale_254_rounds(
        self, mock_module, mock_writer
    ):
        """Test raw 50 on a 0-254 dimmer reads as 20% (19.69), not 19%."""
        dimmer = Dimmer(
            mock_module, 1, "Dimmer", False, True, mock_writer, 0x01, slider_scale=254
        )
        await dimmer.update({"state": 50})
        assert dimmer.get_dimmer_state() == 20

    @pytest.mark.parametrize("slider_scale", [100, 254])
    def test_percent_raw_round_trip(self, mock_module, mock_writer, slider_scale):
        """Test every percentage reads back unchanged after the device echoes it."""
        dimmer = Dimmer(
            mock_module,
            1,
            "Dimmer",
            False,
            True,
            mock_writer,
            0x01,
            slider_scale=slider_scale,
        )
        for percent in range(101):
            raw = dimmer.percent_to_raw(percent)
            assert dimmer.raw_to_percent(raw) == percent

    @pytest.mark.parametrize(
        ("raw", "expected_pct"),
        [
            (0, 0.0),
            (1, 0.1),
            (40, 0.290),
            (85, 0.991),
            (86, 1.018),
            (97, 1.375),
            (127, 3.12),
            (160, 7.68),
            (203, 24.85),
            (204, 25.53),
            (228, 49.17),
            (229, 50.53),
            (243, 74.06),
            (244, 76.11),
            (253, 97.31),
            (254, 100.0),
        ],
    )
    def test_dali_raw_to_percent_float_matches_protocol_table(
        self, raw: int, expected_pct: float
    ):
        """Logarithmic formula matches the VMBDALI / VMBDALI-20 protocol table."""
        assert dali_raw_to_percent_float(raw) == pytest.approx(expected_pct, rel=0.005)

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            (0, 0),
            (1, 1),
            (40, 1),
            (85, 1),
            (86, 1),
            (97, 1),
            (127, 3),
            (170, 10),
            (203, 25),
            (204, 26),
            (228, 49),
            (229, 51),
            (243, 74),
            (244, 76),
            (253, 97),
            (254, 100),
            (255, 100),
        ],
    )
    def test_dali_raw_to_percent(self, raw: int, expected: int):
        """Integer conversion preserves non-zero minimum of 1% and clamps endpoints."""
        assert dali_raw_to_percent(raw) == expected

    @pytest.mark.parametrize(
        ("percent", "expected_raw"),
        [
            (-5, 0),
            (0, 0),
            (0.05, 1),
            (0.1, 1),
            (0.5, 60),
            (1, 85),
            (10, 170),
            (25, 203),
            (50, 229),
            (75, 243),
            (100, 254),
            (120, 254),
        ],
    )
    def test_dali_percent_to_raw(self, percent: float, expected_raw: int):
        """Percentage-to-raw conversion follows the inverse DALI logarithmic curve."""
        assert dali_percent_to_raw(percent) == expected_raw

    @pytest.mark.asyncio
    async def test_logarithmic_dimmer_get_and_set_state(self, mock_module, mock_writer):
        """Logarithmic dimmer uses the DALI curve for both get and set."""
        with patch("velbusaio.channels.commandRegistry") as mock_registry:
            mock_msg_class = Mock()
            mock_registry.get_command.return_value = mock_msg_class
            mock_msg = Mock()
            mock_msg_class.return_value = mock_msg

            dimmer = Dimmer(
                mock_module,
                1,
                "DALI",
                False,
                True,
                mock_writer,
                0x01,
                slider_scale=254,
                logarithmic=True,
            )

            await dimmer.update({"state": 203})
            assert dimmer.get_dimmer_state() == 25

            await dimmer.update({"state": 1})
            assert dimmer.is_on() is True
            assert dimmer.get_dimmer_state() == 1

            await dimmer.set_dimmer_state(50)
            assert mock_msg.dimmer_state == 229

            await dimmer.set_dimmer_state(0.1)
            assert mock_msg.dimmer_state == 1

            await dimmer.set_dimmer_state(0)
            assert mock_msg.dimmer_state == 0

    @pytest.mark.parametrize(
        ("percent", "expected"),
        [
            (-5, 0),
            (0, 0),
            (0.1, 1),
            (0.4, 1),
            (1, 1),
            (50, 50),
            (75, 75),
            (98, 98),
            (99, 99),
            (100, 100),
            (120, 100),
        ],
    )
    def test_normalize_brightness_percent(self, percent: float, expected: int):
        """Manager percent normalization preserves every 0..100 integer and keeps non-zero >= 1."""
        assert normalize_brightness_percent(percent) == expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize("logarithmic", [False, True])
    async def test_dimmer_manager_transport_passes_percent_directly(
        self, mock_module, mock_writer, logarithmic: bool
    ):
        """Under Signum Manager, Dimmer bypasses raw 0..254 conversion on both read and write."""
        mock_module.manager_transport_active.return_value = True
        mock_module.apply_manager_command_effect = AsyncMock()

        dimmer = Dimmer(
            mock_module,
            1,
            "Manager Dimmer",
            False,
            True,
            mock_writer,
            0x05,
            slider_scale=254,
            logarithmic=logarithmic,
        )

        # Every 0..100 integer percentage round-trips with zero drift.
        for pct in range(101):
            await dimmer.update({"state": pct})
            assert dimmer.get_dimmer_state() == pct
            assert dimmer.is_on() is (pct > 0)

        await dimmer.set_dimmer_state(50)
        await dimmer.set_dimmer_state(75, transitiontime=5)
        await dimmer.set_dimmer_state(0.5)
        await dimmer.set_dimmer_state(0)

        mock_writer.assert_not_called()
        assert mock_module.apply_manager_command_effect.await_args_list == [
            (
                (
                    0x05,
                    SetBrightness(
                        channel=1, level=50, transition_time=None, is_percent=True
                    ),
                ),
                {},
            ),
            (
                (
                    0x05,
                    SetBrightness(
                        channel=1, level=75, transition_time=5, is_percent=True
                    ),
                ),
                {},
            ),
            (
                (
                    0x05,
                    SetBrightness(
                        channel=1, level=1, transition_time=None, is_percent=True
                    ),
                ),
                {},
            ),
            (
                (
                    0x05,
                    SetBrightness(
                        channel=1, level=0, transition_time=None, is_percent=True
                    ),
                ),
                {},
            ),
        ]
