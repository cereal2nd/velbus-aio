"""Dimmer (light) Velbus channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
import math
from typing import TYPE_CHECKING

from velbusaio.channels._command import _command_message
from velbusaio.channels._force_inhibit import ForceInhibitSupport
from velbusaio.channels.base import Channel
from velbusaio.command_effects import SetBrightness
from velbusaio.config import ConfigParameter
from velbusaio.message import Message

if TYPE_CHECKING:
    from velbusaio.module import Module

# IEC 62386-102 / VMBDALI logarithmic dimming curve:
#   P(raw) = 10 ** ((raw - 1) / (253 / 3) - 1)   for raw in 1..254
#   raw = 0 -> 0%, raw = 1 -> 0.1%, ..., raw = 254 -> 100%
_DALI_MAX_RAW = 254
_DALI_MIN_PERCENT = 0.1
_DALI_STEPS_PER_DECADE = 253.0 / 3.0


def dali_raw_to_percent_float(raw: int) -> float:
    """Convert a raw DALI arc power level (0..254) to optical output percentage (0.0..100.0)."""
    if raw <= 0:
        return 0.0
    if raw >= _DALI_MAX_RAW:
        return 100.0
    return math.pow(10.0, (raw - 1) / _DALI_STEPS_PER_DECADE - 1.0)


def dali_raw_to_percent(raw: int) -> int:
    """Convert a raw DALI arc power level (0..254) to an integer percentage (0..100).

    Any non-zero level (including 0.1%..0.99% at raw 1..84) returns at least 1 so an
    active light never reports 0%.
    """
    if raw <= 0:
        return 0
    if raw >= _DALI_MAX_RAW:
        return 100
    return max(1, min(100, round(dali_raw_to_percent_float(raw))))


def dali_percent_to_raw(percent: float) -> int:
    """Convert an optical output percentage (0..100) to a raw DALI arc power level (0..254).

    Accepts sub-1% floats down to 0.1% (raw 1); any positive value <= 0.1% maps to raw 1.
    """
    if percent <= 0:
        return 0
    if percent >= 100:
        return _DALI_MAX_RAW
    if percent <= _DALI_MIN_PERCENT:
        return 1
    raw = round(1.0 + _DALI_STEPS_PER_DECADE * (math.log10(percent) + 1.0))
    return max(1, min(_DALI_MAX_RAW, raw))


def normalize_brightness_percent(percent: float) -> int:
    """Normalize a 0..100 percentage to an integer, keeping non-zero values >= 1."""
    if percent <= 0:
        return 0
    if percent >= 100:
        return 100
    return max(1, min(100, round(percent)))


class Dimmer(ForceInhibitSupport, Channel):
    """A Dimmer channel."""

    _state: int = 0

    def __init__(
        self,
        module: Module,
        num: int,
        name: str,
        nameEditable: bool,
        subDevice: bool,
        writer: Callable[[Message], Awaitable[None]],
        address: int,
        slider_scale: int = 100,
        logarithmic: bool = False,
    ) -> None:
        """Initialize the dimmer channel."""
        super().__init__(module, num, name, nameEditable, subDevice, writer, address)

        self.slider_scale = slider_scale
        self.logarithmic = logarithmic
        # VMB4DC has dim values 0(off), 1-99(dimmed), 100(full on)
        # VMB8DC-20 / VMB2DC-20 have linear dim values 0(off), 1-253, 254(full on)
        # VMBDALI / VMBDALI-20 / VMB4LEDPWM-20 have logarithmic (IEC 62386-102)
        # dim values 0(off), 1-254(0.1%-100%), 255(unchanged) on the raw bus.

    def get_categories(self) -> list[str]:
        """Return the categories for this channel."""
        if self.is_hidden():
            return []
        return ["light"]

    def is_on(self) -> bool:
        """Check if a dimmer is turned on."""
        return self._state != 0

    def _is_manager_transport(self) -> bool:
        """Return whether the owning module talks to Signum Manager."""
        return self._module.manager_transport_active() is True

    def raw_to_percent(self, raw: int) -> int:
        """Convert a raw bus dim value to a 0..100 integer percentage."""
        if self.logarithmic:
            return dali_raw_to_percent(raw)
        return round(raw * 100 / self.slider_scale)

    def percent_to_raw(self, percent: float) -> int:
        """Convert a 0..100 percentage to a raw bus dim value."""
        if self.logarithmic:
            return dali_percent_to_raw(percent)
        return round(percent * self.slider_scale / 100)

    def get_dimmer_state(self) -> int:
        """Return the dimmer state as a 0..100 integer percentage."""
        if self._is_manager_transport():
            return int(self._state)
        return self.raw_to_percent(self._state)

    async def set_dimmer_state(self, slider: float, transitiontime: int = 0) -> None:
        """Set dimmer to slider."""
        if self._is_manager_transport():
            await self._module.apply_manager_command_effect(
                self._address,
                SetBrightness(
                    channel=self._num,
                    level=normalize_brightness_percent(slider),
                    transition_time=int(transitiontime) or None,
                    is_percent=True,
                ),
            )
            return
        msg = _command_message(0x07, self._module, self._address)
        setattr(msg, "dimmer_state", self.percent_to_raw(slider))
        setattr(msg, "dimmer_transitiontime", int(transitiontime))
        setattr(msg, "dimmer_channels", [self._num])
        await self._writer(msg)

    async def restore_dimmer_state(self, transitiontime: int = 0) -> None:
        """Restore dimmer to last known state."""
        msg = _command_message(0x11, self._module, self._address)
        if self.slider_scale == 254 and transitiontime == 0:
            # New dimmers treat the trailing bytes as fade mode / unchanged (0x00, 0xFF).
            transitiontime = 0x00FF
        setattr(msg, "dimmer_transitiontime", int(transitiontime))
        setattr(msg, "dimmer_channels", [self._num])
        await self._writer(msg)

    def get_config_parameters(self) -> list[ConfigParameter]:
        """Return discoverable CONFIG parameters for this dimmer channel."""
        return self.get_force_inhibit_config_parameters()
