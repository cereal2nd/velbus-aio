"""Shared channel/property update helpers for handler mixins."""

from __future__ import annotations

from typing import Any

from velbusaio.helpers import keys_exists
from velbusaio.module_state import ModuleMixinState


class ChannelUpdateMixin(ModuleMixinState):
    """Apply channel and property updates; resolve logical channel numbers."""

    async def _update_channel(self, channel: int, updates: dict[str, Any]) -> None:
        item = self.get_led_pwm_items().get(channel)
        if item is not None:
            await item.update(updates)
            return
        try:
            await self._channels[channel].update(updates)
        except KeyError:
            self._log.error(
                f"channel {channel} does not exist for module @ address {self}"
            )

    async def _update_property(
        self, property_name: str, updates: dict[str, Any]
    ) -> None:
        try:
            await self._properties[property_name].update(updates)
        except KeyError:
            self._log.error(
                f"property {property_name} does not exist for module @ address {self}"
            )

    def _translate_channel_name(self, channel: str | int) -> int:
        if keys_exists(
            self._data,
            "ChannelNumbers",
            "Name",
            "Map",
            f"{int(channel):02X}",
        ):
            return int(
                self._data["ChannelNumbers"]["Name"]["Map"][f"{int(channel):02X}"]
            )
        return int(channel)
