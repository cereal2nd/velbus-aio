"""Per-channel action table EEPROM access."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from velbusaio.actions._constants import (
    _EMPTY,
    _LOGGER,
    _SLOT_SIZE_CLASSIC,
    Layout,
    SubjectEncoding,
)
from velbusaio.actions.catalog import channel_to_bit
from velbusaio.actions.shared_store import _SharedSlotStore
from velbusaio.actions.slot import ActionSlot
from velbusaio.exceptions import VelbusConfigError

if TYPE_CHECKING:
    from velbusaio.memory import MemoryBackend


class ActionTable:
    """Action table view for one output channel."""

    def __init__(
        self,
        memory: MemoryBackend,
        *,
        channel: int,
        bank: int,
        slot_count: int = 39,
        slot_size: int = _SLOT_SIZE_CLASSIC,
        catalog_id: str = "relay_classic",
        noc_address: int | None = None,
        layout: Layout = "per_channel",
        subject_encoding: SubjectEncoding | None = None,
        release_bit: bool = False,
        shared_store: _SharedSlotStore | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        """Initialize an action table for one channel."""
        self._memory = memory
        self.channel = channel
        self.bank = bank
        self.slot_count = slot_count
        self.slot_size = slot_size
        self.catalog_id = catalog_id
        self.noc_address = noc_address
        self.layout = layout
        self.subject_encoding = subject_encoding
        self.release_bit = release_bit
        self._shared = shared_store
        self._log = logger or _LOGGER
        self._slots: list[ActionSlot] | None = None
        self._normal_closed: bool | None = None

    @property
    def loaded(self) -> bool:
        """Return True when slots have been read from the module."""
        if self._shared is not None:
            return self._shared.slots is not None
        return self._slots is not None

    @property
    def shared_store(self) -> _SharedSlotStore | None:
        """Return the shared slot store, if this table uses one."""
        return self._shared

    def clear_decoded_cache(self) -> None:
        """Drop decoded action-table state without clearing EEPROM bytes."""
        self._slots = None
        self._normal_closed = None

    def decode_from_cache(self) -> bool:
        """Decode this table from the shadow EEPROM cache without bus access."""
        if self.loaded:
            return True
        if self._shared is not None:
            if not self._shared.decode_from_cache():
                return False
        else:
            length = self.slot_count * self.slot_size
            raw = self._memory.get_cached_range(self.bank, length)
            if raw is None:
                return False
            slots: list[ActionSlot] = []
            for slot in range(self.slot_count):
                offset = slot * self.slot_size
                slots.append(
                    ActionSlot.from_bytes(
                        slot,
                        raw[offset : offset + self.slot_size],
                        self.catalog_id,
                        slot_size=self.slot_size,
                        subject_encoding=self.subject_encoding,
                        release_bit=self.release_bit,
                    )
                )
            self._slots = slots
        if self.noc_address is not None:
            cached = self._memory.get_cached(self.noc_address)
            if cached is not None:
                self._normal_closed = cached == 0x00
        return True

    def _slot_address(self, slot: int) -> int:
        if self._shared is not None:
            return self._shared.slot_address(slot)
        if slot < 0 or slot >= self.slot_count:
            raise VelbusConfigError(
                f"Slot {slot} out of range 0..{self.slot_count - 1}"
            )
        return self.bank + (slot * self.slot_size)

    async def load(self, *, force: bool = False) -> list[ActionSlot]:
        """Read all slots from module memory."""
        if force:
            length = self.slot_count * self.slot_size
            self._memory.invalidate(self.bank, self.bank + length - 1)
            self._slots = None
        elif self.decode_from_cache():
            return self.get_slots(include_empty=True)
        if self._shared is not None:
            slots = await self._shared.load(force=force)
        elif self._slots is not None and not force:
            slots = self._slots
        else:
            length = self.slot_count * self.slot_size
            raw = await self._memory.read_bytes(self.bank, length, use_cache=not force)
            slots = []
            for slot in range(self.slot_count):
                offset = slot * self.slot_size
                slots.append(
                    ActionSlot.from_bytes(
                        slot,
                        raw[offset : offset + self.slot_size],
                        self.catalog_id,
                        slot_size=self.slot_size,
                        subject_encoding=self.subject_encoding,
                        release_bit=self.release_bit,
                    )
                )
            self._slots = slots

        if self.noc_address is not None and (force or self._normal_closed is None):
            value = await self._memory.read_byte(self.noc_address, use_cache=not force)
            self._normal_closed = value == 0x00

        return list(slots)

    def _all_slots(self) -> list[ActionSlot]:
        if self._shared is not None:
            if self._shared.slots is None:
                raise VelbusConfigError("Action table not loaded; call load() first")
            return self._shared.slots
        if self._slots is None:
            raise VelbusConfigError("Action table not loaded; call load() first")
        return self._slots

    def get_slots(self, *, include_empty: bool = False) -> list[ActionSlot]:
        """Return cached slots for this channel; raises if not loaded."""
        slots = self._all_slots()
        if self.layout == "shared":
            slots = [
                slot
                for slot in slots
                if slot.empty or slot.matches_channel(self.channel)
            ]
        if include_empty:
            return list(slots)
        return [slot for slot in slots if not slot.empty]

    async def get_actions(
        self, *, refresh: bool = False, include_empty: bool = False
    ) -> list[ActionSlot]:
        """Load if needed and return slots for this channel."""
        if refresh:
            await self.load(force=True)
        elif not self.loaded and not self.decode_from_cache():
            await self.load(force=False)
        return self.get_slots(include_empty=include_empty)

    async def load_noc(self, *, refresh: bool = False) -> None:
        """Load only the NO/NC contact byte for this channel."""
        if self.noc_address is None:
            return
        if self._normal_closed is not None and not refresh:
            return
        value = await self._memory.read_byte(self.noc_address, use_cache=not refresh)
        self._normal_closed = value == 0x00

    async def get_normal_closed(self, *, refresh: bool = False) -> bool | None:
        """Return True when the relay contact is programmed as NC."""
        if self.noc_address is None:
            return None
        if self._normal_closed is not None and not refresh:
            return self._normal_closed
        if not refresh:
            cached = self._memory.get_cached(self.noc_address)
            if cached is not None:
                self._normal_closed = cached == 0x00
                return self._normal_closed
        value = await self._memory.read_byte(self.noc_address, use_cache=not refresh)
        self._normal_closed = value == 0x00
        return self._normal_closed

    def find_free_slot(self) -> int:
        """Return the first unused slot index in the backing table."""
        for slot in self._all_slots():
            if slot.empty:
                return slot.slot
        raise VelbusConfigError("Action table is full")

    async def set_action(
        self,
        *,
        source_address: int,
        action: str | int,
        source_channel: int | None = None,
        source_bit: int | None = None,
        time1: int = _EMPTY,
        time2: int = _EMPTY,
        time3: int = _EMPTY,
        time4: int = _EMPTY,
        on_release: bool = False,
        slot: int | None = None,
    ) -> ActionSlot:
        """Program a slot (auto-picks a free slot when slot is None)."""
        await self.load()
        bit = (
            source_bit
            if source_bit is not None
            else channel_to_bit(source_channel or 1)
        )
        if slot is None:
            for existing in self.get_slots():
                if existing.source_address == (
                    source_address & 0xFF
                ) and existing.source_bit == (bit & 0xFF):
                    slot = existing.slot
                    break
            else:
                slot = self.find_free_slot()

        entry = ActionSlot.create(
            slot,
            source_address=source_address,
            source_channel=source_channel,
            source_bit=source_bit,
            action=action,
            time1=time1,
            time2=time2,
            time3=time3,
            time4=time4,
            on_release=on_release,
            subject_channel=self.channel if self.layout == "shared" else None,
            catalog_id=self.catalog_id,
            slot_size=self.slot_size,
            subject_encoding=self.subject_encoding,
            release_bit=self.release_bit,
        )
        await self._write_slot(entry)
        return entry

    async def clear_action(self, slot: int) -> ActionSlot:
        """Clear one slot back to 0xFF."""
        await self.load()
        entry = ActionSlot.empty_slot(
            slot,
            self.catalog_id,
            slot_size=self.slot_size,
            subject_encoding=self.subject_encoding,
            release_bit=self.release_bit,
        )
        await self._write_slot(entry)
        return entry

    async def clear_actions_for_source(
        self,
        source_address: int,
        *,
        source_channel: int | None = None,
        source_bit: int | None = None,
    ) -> list[ActionSlot]:
        """Clear all slots matching a source for this channel."""
        await self.load()
        bit = None
        if source_bit is not None:
            bit = source_bit & 0xFF
        elif source_channel is not None:
            bit = channel_to_bit(source_channel)

        cleared: list[ActionSlot] = []
        for entry in list(self.get_slots()):
            if entry.source_address != (source_address & 0xFF):
                continue
            if bit is not None and entry.source_bit != bit:
                continue
            cleared.append(await self.clear_action(entry.slot))
        return cleared

    async def set_normal_closed(self, normal_closed: bool) -> None:
        """Program NO (False) or NC (True) contact behaviour."""
        if self.noc_address is None:
            raise VelbusConfigError("This channel has no NO/NC memory address")
        await self._memory.write_byte(self.noc_address, 0x00 if normal_closed else 0xFF)
        self._normal_closed = normal_closed

    async def _write_slot(self, entry: ActionSlot) -> None:
        if self._shared is not None:
            await self._shared.write_slot(entry)
            return
        address = self._slot_address(entry.slot)
        await self._memory.write_bytes(address, entry.to_bytes())
        if self._slots is None:
            self._slots = [
                ActionSlot.empty_slot(
                    i,
                    self.catalog_id,
                    slot_size=self.slot_size,
                    subject_encoding=self.subject_encoding,
                    release_bit=self.release_bit,
                )
                for i in range(self.slot_count)
            ]
        self._slots[entry.slot] = entry
        self._log.debug(
            "Wrote action slot %s @ 0x%04X: %s",
            entry.slot,
            address,
            entry.to_dict(),
        )
