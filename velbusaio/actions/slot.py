"""Action slot datamodel and serialization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from velbusaio.actions._constants import (
    _EMPTY,
    _SLOT_SIZE_CLASSIC,
    _SLOT_SIZE_V2,
    SubjectEncoding,
)
from velbusaio.actions.catalog import (
    action_label,
    bit_to_channel,
    channel_to_bit,
    load_action_catalog,
    resolve_action_code,
)
from velbusaio.exceptions import VelbusConfigError


@dataclass(slots=True)
class ActionSlot:
    """One programmed input→output action slot."""

    slot: int
    source_address: int
    source_bit: int
    action_code: int
    time1: int
    time2: int
    time3: int
    catalog_id: str = "relay_classic"
    time4: int = _EMPTY
    on_release: bool = False
    slot_size: int = _SLOT_SIZE_CLASSIC
    subject_encoding: SubjectEncoding | None = None
    release_bit: bool = False

    @property
    def _uses_release_bit(self) -> bool:
        return self.release_bit

    def matches_channel(self, channel: int) -> bool:
        """Return True when this slot targets the given subject channel."""
        encoding = self.subject_encoding
        if encoding is None:
            return True
        if encoding == "param2_bitmask":
            mask = self.time2
            if mask in (0, _EMPTY):
                return False
            try:
                return bool(mask & channel_to_bit(channel))
            except VelbusConfigError:
                return False
        return self.subject_channel == channel

    @property
    def empty(self) -> bool:
        """Return True when the slot is unused (all 0xFF or invalid source)."""
        values = [
            self.source_address,
            self.source_bit,
            self.action_code,
            self.time1,
            self.time2,
        ]
        if self.slot_size >= _SLOT_SIZE_CLASSIC:
            values.append(self.time3)
        if self.slot_size >= _SLOT_SIZE_V2:
            values.append(self.time4)
        if all(value == _EMPTY for value in values):
            return True
        # Uninitialized EEPROM can contain 0x00 bytes; invalid sources are not programmed.
        return self.source_address in (0, _EMPTY)

    @property
    def source_channel(self) -> int | None:
        """Best-effort 1-based source channel from the bit mask."""
        return bit_to_channel(self.source_bit)

    @property
    def subject_channel(self) -> int | None:
        """Subject channel for shared tables."""
        encoding = self.subject_encoding
        if encoding == "param4":
            if self.time4 in (0, _EMPTY):
                return None
            return self.time4
        if encoding == "param3":
            if self.time3 in (0, _EMPTY):
                return None
            return self.time3
        if encoding == "param3_low3":
            if self.time3 == _EMPTY:
                return None
            channel = self.time3 & 0x07
            return channel or None
        if encoding == "param2":
            if self.time2 in (0, _EMPTY):
                return None
            return self.time2
        if encoding == "param2_bitmask":
            return bit_to_channel(self.time2)
        return None

    @property
    def action_key(self) -> str | None:
        """Catalog key for the action, if known."""
        catalog = load_action_catalog(self.catalog_id)
        meta = catalog.get("actions", {}).get(f"{self.action_code:02X}")
        return None if meta is None else str(meta.get("key"))

    @property
    def action_label(self) -> str:
        """Human-readable action label."""
        return action_label(self.catalog_id, self.action_code)

    @property
    def wire_action_byte(self) -> int:
        """Action byte as stored in EEPROM."""
        if self._uses_release_bit:
            return (
                (0x80 if self.on_release else 0x00) | (self.action_code & 0x7F)
            ) & 0xFF
        return self.action_code & 0xFF

    def to_bytes(self) -> bytes:
        """Serialize the slot to EEPROM bytes."""
        if self.empty:
            return bytes([_EMPTY] * self.slot_size)
        data = [
            self.source_address & 0xFF,
            self.source_bit & 0xFF,
            self.wire_action_byte,
            self.time1 & 0xFF,
            self.time2 & 0xFF,
        ]
        if self.slot_size >= _SLOT_SIZE_CLASSIC:
            data.append(self.time3 & 0xFF)
        if self.slot_size >= _SLOT_SIZE_V2:
            data.append(self.time4 & 0xFF)
        return bytes(data)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation."""
        payload = {
            "slot": self.slot,
            "empty": self.empty,
            "source_address": None if self.empty else self.source_address,
            "source_bit": None if self.empty else self.source_bit,
            "source_channel": self.source_channel,
            "action_code": None if self.empty else self.action_code,
            "action_key": self.action_key,
            "action_label": None if self.empty else self.action_label,
            "time1": None if self.empty else self.time1,
            "time2": None if self.empty else self.time2,
        }
        if self.slot_size >= _SLOT_SIZE_CLASSIC:
            payload["time3"] = None if self.empty else self.time3
        if self.slot_size >= _SLOT_SIZE_V2:
            payload["time4"] = None if self.empty else self.time4
        if self.subject_encoding is not None:
            payload["subject_channel"] = self.subject_channel
            if self.release_bit:
                payload["on_release"] = None if self.empty else self.on_release
            if self.subject_encoding == "param2_bitmask" and not self.empty:
                payload["subject_mask"] = self.time2
        return payload

    @classmethod
    def empty_slot(
        cls,
        slot: int,
        catalog_id: str = "relay_classic",
        *,
        slot_size: int = _SLOT_SIZE_CLASSIC,
        subject_encoding: SubjectEncoding | None = None,
        release_bit: bool = False,
    ) -> ActionSlot:
        """Create an unused slot."""
        return cls(
            slot=slot,
            source_address=_EMPTY,
            source_bit=_EMPTY,
            action_code=_EMPTY,
            time1=_EMPTY,
            time2=_EMPTY,
            time3=_EMPTY,
            time4=_EMPTY,
            catalog_id=catalog_id,
            slot_size=slot_size,
            subject_encoding=subject_encoding,
            release_bit=release_bit,
        )

    @classmethod
    def from_bytes(
        cls,
        slot: int,
        data: bytes,
        catalog_id: str = "relay_classic",
        *,
        slot_size: int | None = None,
        subject_encoding: SubjectEncoding | None = None,
        release_bit: bool = False,
    ) -> ActionSlot:
        """Parse an EEPROM slot."""
        size = slot_size or len(data)
        if len(data) < size:
            raise VelbusConfigError(
                f"Action slot requires {size} bytes, got {len(data)}"
            )
        action_byte = data[2]
        if release_bit:
            on_release = bool(action_byte & 0x80)
            action_code = action_byte & 0x7F if action_byte != _EMPTY else _EMPTY
        else:
            on_release = False
            action_code = action_byte
        return cls(
            slot=slot,
            source_address=data[0],
            source_bit=data[1],
            action_code=action_code,
            time1=data[3],
            time2=data[4],
            time3=data[5] if size >= _SLOT_SIZE_CLASSIC else _EMPTY,
            time4=data[6] if size >= _SLOT_SIZE_V2 else _EMPTY,
            on_release=on_release,
            catalog_id=catalog_id,
            slot_size=size,
            subject_encoding=subject_encoding,
            release_bit=release_bit,
        )

    @classmethod
    def create(
        cls,
        slot: int,
        *,
        source_address: int,
        source_channel: int | None = None,
        source_bit: int | None = None,
        action: str | int,
        time1: int = _EMPTY,
        time2: int = _EMPTY,
        time3: int = _EMPTY,
        time4: int = _EMPTY,
        on_release: bool = False,
        subject_channel: int | None = None,
        catalog_id: str = "relay_classic",
        slot_size: int = _SLOT_SIZE_CLASSIC,
        subject_encoding: SubjectEncoding | None = None,
        release_bit: bool = False,
    ) -> ActionSlot:
        """Build a programmed slot from friendly arguments."""
        if source_bit is None:
            if source_channel is None:
                raise VelbusConfigError("Provide source_channel or source_bit")
            source_bit = channel_to_bit(source_channel)
        action_code = resolve_action_code(catalog_id, action)
        if subject_channel is not None:
            if subject_encoding == "param4":
                time4 = subject_channel
            elif subject_encoding == "param3":
                time3 = subject_channel
            elif subject_encoding == "param3_low3":
                time3 = (
                    (time3 & 0xF8) | (subject_channel & 0x07)
                    if time3 != _EMPTY
                    else (subject_channel & 0x07)
                )
            elif subject_encoding == "param2":
                time2 = subject_channel
            elif subject_encoding == "param2_bitmask":
                time2 = channel_to_bit(subject_channel)
            else:
                time4 = subject_channel
        return cls(
            slot=slot,
            source_address=source_address & 0xFF,
            source_bit=source_bit & 0xFF,
            action_code=action_code & 0x7F if release_bit else action_code,
            time1=time1 & 0xFF,
            time2=time2 & 0xFF,
            time3=time3 & 0xFF,
            time4=time4 & 0xFF,
            on_release=on_release,
            catalog_id=catalog_id,
            slot_size=slot_size,
            subject_encoding=subject_encoding,
            release_bit=release_bit,
        )
