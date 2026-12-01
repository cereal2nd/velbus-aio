"""Shared runtime inhibit / forced bus commands for output channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from velbusaio.command_registry import commandRegistry
from velbusaio.config import ConfigParameter

if TYPE_CHECKING:
    from velbusaio.message import Message
    from velbusaio.module import Module


async def _send_force_inhibit_command(
    module: Module,
    address: int,
    channel_num: int,
    writer: Callable[[Message], Awaitable[None]],
    on_code: int,
    off_code: int,
    state: bool,
) -> None:
    """Send a forced-on/off or inhibit command for one channel."""
    from velbusaio.channels._command import _command_message  # noqa: PLC0415

    code = on_code if state else off_code
    msg = _command_message(code, module, address)
    setattr(msg, "channel", channel_num)
    if state:
        setattr(msg, "delay_time", 0xFFFFFF)  # Permanent
    await writer(msg)


class ForceInhibitSupport:
    """Mixin for relay, dimmer, and blind channels with force/inhibit commands."""

    _inhibit = False
    _forced_on = False
    _forced_off = False

    if TYPE_CHECKING:
        _module: Module
        _address: int
        _num: int
        _writer: Callable[[Message], Awaitable[None]]

    def is_inhibit(self) -> bool:
        """Return if this channel is inhibited."""
        return self._inhibit

    def is_forced_on(self) -> bool:
        """Return if this channel is forced on (or up for blinds)."""
        return self._forced_on

    def is_forced_off(self) -> bool:
        """Return if this channel is forced off (or down for blinds)."""
        return self._forced_off

    def supports_inhibit(self) -> bool:
        """Return True when inhibit / cancel-inhibit commands are available."""
        return commandRegistry.has_command(0x16, self._module.get_type())

    def supports_forced_on(self) -> bool:
        """Return True when forced-on / cancel-forced-on commands are available."""
        return commandRegistry.has_command(0x14, self._module.get_type())

    def supports_forced_off(self) -> bool:
        """Return True when forced-off / cancel-forced-off commands are available."""
        return commandRegistry.has_command(0x12, self._module.get_type())

    async def set_forced_on(self, state: bool) -> None:
        """Set or cancel forced on."""
        await _send_force_inhibit_command(
            self._module, self._address, self._num, self._writer, 0x14, 0x15, state
        )

    async def set_forced_off(self, state: bool) -> None:
        """Set or cancel forced off."""
        await _send_force_inhibit_command(
            self._module, self._address, self._num, self._writer, 0x12, 0x13, state
        )

    async def set_inhibit(self, state: bool) -> None:
        """Set or cancel inhibit."""
        await _send_force_inhibit_command(
            self._module, self._address, self._num, self._writer, 0x16, 0x17, state
        )

    def get_force_inhibit_config_parameters(
        self,
        *,
        forced_on_key: str = "forced_on",
        forced_off_key: str = "forced_off",
        forced_on_label: str = "Forced on",
        forced_off_label: str = "Forced off",
    ) -> list[ConfigParameter]:
        """Return inhibit / forced bool parameters for Home Assistant entities."""
        params: list[ConfigParameter] = []
        if self.supports_inhibit():
            params.append(
                ConfigParameter(
                    key="inhibit",
                    label="Inhibit",
                    kind="bool",
                    getter=self._get_inhibit_value,
                    setter=self.set_inhibit,
                    channel=self._num,
                )
            )
        if self.supports_forced_on():
            params.append(
                ConfigParameter(
                    key=forced_on_key,
                    label=forced_on_label,
                    kind="bool",
                    getter=self._get_forced_on_value,
                    setter=self.set_forced_on,
                    channel=self._num,
                )
            )
        if self.supports_forced_off():
            params.append(
                ConfigParameter(
                    key=forced_off_key,
                    label=forced_off_label,
                    kind="bool",
                    getter=self._get_forced_off_value,
                    setter=self.set_forced_off,
                    channel=self._num,
                )
            )
        return params

    async def _get_inhibit_value(self) -> bool:
        return self.is_inhibit()

    async def _get_forced_on_value(self) -> bool:
        return self.is_forced_on()

    async def _get_forced_off_value(self) -> bool:
        return self.is_forced_off()
