"""Shared EEPROM slot cache for -20 / input style modules."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from velbusaio.actions._constants import SubjectEncoding
from velbusaio.actions.slot import ActionSlot
from velbusaio.exceptions import VelbusConfigError

if TYPE_CHECKING:
    from velbusaio.memory import MemoryBackend


class _SharedSlotStore:
    """Shared EEPROM slot cache for -20 / input style modules."""

    def __init__(
        self,
        memory: MemoryBackend,
        *,
        bank: int,
        slot_count: int,
        slot_size: int,
        catalog_id: str,
        subject_encoding: SubjectEncoding,
        release_bit: bool,
        logger: logging.Logger,
    ) -> None:
        self.memory = memory
        self.bank = bank
        self.slot_count = slot_count
        self.slot_size = slot_size
        self.catalog_id = catalog_id
        self.subject_encoding = subject_encoding
        self.release_bit = release_bit
        self._log = logger
        self.slots: list[ActionSlot] | None = None

    def _decode_slots(self, raw: bytes) -> list[ActionSlot]:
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
        return slots

    def decode_from_cache(self) -> bool:
        """Decode slots from the shadow EEPROM cache without bus access."""
        if self.slots is not None:
            return True
        length = self.slot_count * self.slot_size
        raw = self.memory.get_cached_range(self.bank, length)
        if raw is None:
            return False
        self.slots = self._decode_slots(raw)
        return True

    async def load(self, *, force: bool = False) -> list[ActionSlot]:
        if self.slots is not None and not force:
            return self.slots
        if not force and self.decode_from_cache():
            assert self.slots is not None
            return self.slots
        if force:
            length = self.slot_count * self.slot_size
            self.memory.invalidate(self.bank, self.bank + length - 1)
            self.slots = None
        length = self.slot_count * self.slot_size
        raw = await self.memory.read_bytes(self.bank, length, use_cache=not force)
        self.slots = self._decode_slots(raw)
        return self.slots

    def slot_address(self, slot: int) -> int:
        if slot < 0 or slot >= self.slot_count:
            raise VelbusConfigError(
                f"Slot {slot} out of range 0..{self.slot_count - 1}"
            )
        return self.bank + (slot * self.slot_size)

    async def write_slot(self, entry: ActionSlot) -> None:
        address = self.slot_address(entry.slot)
        await self.memory.write_bytes(address, entry.to_bytes())
        if self.slots is None:
            self.slots = [
                ActionSlot.empty_slot(
                    i,
                    self.catalog_id,
                    slot_size=self.slot_size,
                    subject_encoding=self.subject_encoding,
                    release_bit=self.release_bit,
                )
                for i in range(self.slot_count)
            ]
        self.slots[entry.slot] = entry
        self._log.debug(
            "Wrote shared action slot %s @ 0x%04X: %s",
            entry.slot,
            address,
            entry.to_dict(),
        )
