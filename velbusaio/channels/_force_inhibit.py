"""Shared runtime inhibit / forced bus commands for output channels."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, ClassVar, cast

from velbusaio.command_registry import commandRegistry
from velbusaio.config import ConfigParameter
from velbusaio.messages.override_command import (
    PERMANENT,
    OverrideCommandMessage,
    TimedOverrideCommandMessage,
)

if TYPE_CHECKING:
    from velbusaio.message import Message
    from velbusaio.module import Module


class ForceInhibitSupport:
    """Mixin for relay, dimmer, and blind channels with force/inhibit commands."""

    # Override -> (command that starts it, command that cancels it)
    override_commands: ClassVar[dict[str, tuple[int, int]]] = {
        "inhibit": (0x16, 0x17),
        "forced_on": (0x14, 0x15),
        "forced_off": (0x12, 0x13),
    }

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
        return self._supports_override("inhibit")

    def supports_forced_on(self) -> bool:
        """Return True when forced-on / cancel-forced-on commands are available."""
        return self._supports_override("forced_on")

    def supports_forced_off(self) -> bool:
        """Return True when forced-off / cancel-forced-off commands are available."""
        return self._supports_override("forced_off")

    def _supports_override(self, override: str) -> bool:
        start, _ = self.override_commands[override]
        return commandRegistry.has_command(start, self._module.get_type())

    async def set_forced_on(self, state: bool) -> None:
        """Set or cancel forced on (or up for blinds)."""
        await self._set_override("forced_on", state)

    async def set_forced_off(self, state: bool) -> None:
        """Set or cancel forced off (or down for blinds)."""
        await self._set_override("forced_off", state)

    async def set_inhibit(self, state: bool) -> None:
        """Set or cancel inhibit."""
        await self._set_override("inhibit", state)

    async def _set_override(self, override: str, state: bool) -> None:
        """Start or cancel an override of this channel."""
        from velbusaio.channels._command import _command_message  # noqa: PLC0415

        start, cancel = self.override_commands[override]
        msg = cast(
            "OverrideCommandMessage",
            _command_message(start if state else cancel, self._module, self._address),
        )
        msg.channels = [self._num]
        if isinstance(msg, TimedOverrideCommandMessage):
            msg.delay_time = PERMANENT
        await self._writer(msg)
        if not self._module.manager_transport_active():
            await self._module.handle_override_command(msg)

    def assumed_override(self, message: OverrideCommandMessage) -> dict[str, bool]:
        """Return what a command changes if the module never reports overrides.

        As their manuals say, modules skip "forced on" while forced off, and "inhibit"
        while forced on or off. Timed overrides are left out: nobody tells when they end.
        """
        for override, (start, cancel) in self.override_commands.items():
            if message.command_code == cancel:
                return {override: False}
            if message.command_code == start and message.is_permanent():
                skipped = (override != "forced_off" and self._forced_off) or (
                    override == "inhibit" and self._forced_on
                )
                return {} if skipped else {override: True}
        return {}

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
