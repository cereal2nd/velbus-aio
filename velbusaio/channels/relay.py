"""Relay (switch) Velbus channels."""

from __future__ import annotations

from velbusaio.channels._command import _command_message
from velbusaio.channels._force_inhibit import ForceInhibitSupport
from velbusaio.channels.base import Channel
from velbusaio.config import ConfigParameter


class Relay(ForceInhibitSupport, Channel):
    """A Relay channel."""

    _on: bool | None = None
    _enabled = True
    _disabled = False

    def get_categories(self) -> list[str]:
        """Return the categories for this channel."""
        if self._enabled:
            return ["switch"]
        return []

    def is_on(self) -> bool | None:
        """Return if this relay is on."""
        return self._on

    def is_disabled(self) -> bool:
        """Return if this relay is disabled."""
        return self._disabled

    async def turn_on(self) -> None:
        """Send the turn on message."""
        msg = _command_message(0x02, self._module, self._address)
        setattr(msg, "relay_channels", [self._num])
        await self._writer(msg)

    async def turn_off(self) -> None:
        """Send the turn off message."""
        msg = _command_message(0x01, self._module, self._address)
        setattr(msg, "relay_channels", [self._num])
        await self._writer(msg)

    async def set_name_persistent(self, name: str) -> None:
        """Write this channel's name to module EEPROM."""
        await self._module.set_channel_name_persistent(self._num, name)

    async def get_normal_closed(self, *, refresh: bool = False) -> bool | None:
        """Return True when this relay is programmed as normally closed."""
        table = self.get_action_table()
        if table is None:
            return None
        return await table.get_normal_closed(refresh=refresh)

    async def set_normal_closed(self, normal_closed: bool) -> None:
        """Program NO/NC contact behaviour in EEPROM."""
        table = self.get_action_table()
        if table is None:
            raise RuntimeError(f"Channel {self._num} has no action table")
        await table.set_normal_closed(normal_closed)

    def get_config_parameters(self) -> list[ConfigParameter]:
        """Return discoverable CONFIG parameters for this relay channel."""
        params: list[ConfigParameter] = [
            ConfigParameter(
                key="name",
                label="Channel name",
                kind="text",
                getter=self._get_name_value,
                setter=self.set_name_persistent,
                max_length=16,
                channel=self._num,
                entity=False,
            ),
        ]
        params.extend(self.get_force_inhibit_config_parameters())
        table = self.get_action_table()
        if table is not None and table.noc_address is not None:
            params.append(
                ConfigParameter(
                    key="contact",
                    label="Contact",
                    kind="select",
                    getter=self._get_contact_value,
                    setter=self._set_contact_value,
                    options=["NO", "NC"],
                    channel=self._num,
                    entity=False,
                )
            )
        return params

    async def _get_name_value(self) -> str:
        return self.get_name()

    async def _get_contact_value(self) -> str:
        normal_closed = await self.get_normal_closed()
        if normal_closed is None:
            return "NO"
        return "NC" if normal_closed else "NO"

    async def _set_contact_value(self, value: str) -> None:
        await self.set_normal_closed(str(value).upper() == "NC")
