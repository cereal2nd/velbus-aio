"""Construct action tables from module specification blocks."""

from __future__ import annotations

from collections.abc import Sequence
import logging
from typing import TYPE_CHECKING, Any

from velbusaio.actions._constants import (
    _LOGGER,
    _RELEASE_BIT_ENCODINGS,
    _SLOT_SIZE_CLASSIC,
    _SLOT_SIZE_V2,
    Layout,
    SubjectEncoding,
)
from velbusaio.actions.shared_store import _SharedSlotStore
from velbusaio.actions.table import ActionTable
from velbusaio.exceptions import VelbusConfigError

if TYPE_CHECKING:
    from velbusaio.memory import MemoryBackend


def reserved_ranges(memory_spec: dict[str, Any] | None) -> list[tuple[int, int]]:
    """Return the EEPROM ranges an action table must never touch.

    The module name and the channel names live in the same address space as the
    action table. A spec that sizes its table for the wrong firmware build runs
    straight into them: reading returns name characters dressed up as actions,
    and writing corrupts the name.
    """
    ranges: list[tuple[int, int]] = []
    if not memory_spec:
        return ranges

    sources = [memory_spec.get("ModuleName")]
    sources.extend(
        value
        for value in (memory_spec.get("Channels") or {}).values()
        if isinstance(value, str)
    )
    for source in sources:
        for raw_part in (source or "").split(";"):
            part = raw_part.strip()
            if "-" not in part:
                continue
            low, _, high = part.partition("-")
            try:
                ranges.append((int(low, 16), int(high, 16)))
            except ValueError:
                continue
    return ranges


def _slots_before_reserved(
    bank: int, slot_count: int, slot_size: int, reserved: Sequence[tuple[int, int]]
) -> int:
    """Return how many slots fit between bank and the nearest reserved range."""
    limit = min(
        (low for low, _high in reserved if low > bank),
        default=None,
    )
    if limit is None:
        return slot_count
    return max(0, min(slot_count, (limit - bank) // slot_size))


def build_action_tables(
    memory: MemoryBackend,
    spec: dict[str, Any],
    logger: logging.Logger | None = None,
    *,
    reserved: Sequence[tuple[int, int]] | None = None,
) -> dict[int, ActionTable]:
    """Build per-channel ActionTable instances from a module_spec ActionTable block.

    `reserved` holds ranges the table must stay out of, as returned by
    reserved_ranges(). Slots that would fall inside one are dropped and a
    NO/NC address that lands in one is ignored, so a spec that disagrees with
    the module's firmware costs a few slots instead of the module name.
    """
    if not spec:
        return {}
    log = logger or _LOGGER
    layout: Layout = spec.get("layout", "per_channel")
    slot_count = int(spec.get("slot_count", 39))
    slot_size = int(spec.get("slot_size", _SLOT_SIZE_CLASSIC))
    catalog_id = str(spec.get("actions", "relay_classic"))
    subject_encoding: SubjectEncoding | None = spec.get("subject_encoding")
    if subject_encoding is None and layout == "shared":
        subject_encoding = "param4" if slot_size >= _SLOT_SIZE_V2 else "param3_low3"
    release_bit = spec.get("release_bit")
    if release_bit is None:
        release_bit = subject_encoding in _RELEASE_BIT_ENCODINGS
    else:
        release_bit = bool(release_bit)
    channels = spec.get("channels", {})
    tables: dict[int, ActionTable] = {}
    guard = list(reserved or ())

    shared_store: _SharedSlotStore | None = None
    shared_bank = 0
    shared_slot_count = slot_count
    if layout == "shared":
        if subject_encoding is None:
            raise VelbusConfigError("Shared action tables require subject_encoding")
        shared_bank = int(str(spec["bank"]), 16)
        shared_slot_count = _slots_before_reserved(
            shared_bank, slot_count, slot_size, guard
        )
        if shared_slot_count < slot_count:
            log.warning(
                "Action table at 0x%04X declares %d slots but only %d fit before "
                "reserved memory; ignoring the rest",
                shared_bank,
                slot_count,
                shared_slot_count,
            )
        shared_store = _SharedSlotStore(
            memory,
            bank=shared_bank,
            slot_count=shared_slot_count,
            slot_size=slot_size,
            catalog_id=catalog_id,
            subject_encoding=subject_encoding,
            release_bit=release_bit,
            logger=log,
        )

    for chan_key, chan_spec in channels.items():
        channel = int(chan_key)
        bank = shared_bank if layout == "shared" else int(str(chan_spec["bank"]), 16)
        if layout == "shared":
            channel_slot_count = shared_slot_count
        else:
            channel_slot_count = _slots_before_reserved(
                bank, slot_count, slot_size, guard
            )
            if channel_slot_count < slot_count:
                log.warning(
                    "Action table for channel %d at 0x%04X declares %d slots but "
                    "only %d fit before reserved memory; ignoring the rest",
                    channel,
                    bank,
                    slot_count,
                    channel_slot_count,
                )

        noc = chan_spec.get("noc_address")
        noc_address = int(str(noc), 16) if noc is not None else None
        if noc_address is not None and any(
            low <= noc_address <= high for low, high in guard
        ):
            log.warning(
                "NO/NC address 0x%04X for channel %d falls inside reserved memory; "
                "not reading or writing it",
                noc_address,
                channel,
            )
            noc_address = None

        tables[channel] = ActionTable(
            memory,
            channel=channel,
            bank=bank,
            slot_count=channel_slot_count,
            slot_size=slot_size,
            catalog_id=catalog_id,
            noc_address=noc_address,
            layout=layout,
            subject_encoding=subject_encoding,
            release_bit=release_bit,
            shared_store=shared_store,
            logger=log,
        )
    return tables
