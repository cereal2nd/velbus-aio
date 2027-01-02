"""Factory builders for declarative message hook methods."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from velbusaio.message import Message
from velbusaio.message_fields._types import (
    DataToBinaryFn,
    InitFn,
    PopulateFn,
    SetDefaultsFn,
    ToJsonBasicFn,
    ToJsonFn,
)
from velbusaio.message_fields.field import Field

if TYPE_CHECKING:
    from velbusaio.message_fields.declarative import DeclarativeMessage


def install_generated_method(
    cls: type[DeclarativeMessage],
    name: str,
    implementation: PopulateFn
    | SetDefaultsFn
    | InitFn
    | DataToBinaryFn
    | ToJsonBasicFn
    | ToJsonFn,
) -> None:
    """Attach a factory-built function on the class (avoids mypy method-assign on overrides)."""
    setattr(cls, name, implementation)


def collect_fields(cls: type) -> dict[str, Field]:
    """Collect Field descriptors from the class MRO."""
    fields: dict[str, Field] = {}
    for base in reversed(cls.__mro__):
        if base is object:
            continue
        fields.update(
            {
                name: value
                for name, value in base.__dict__.items()
                if isinstance(value, Field)
            }
        )
    return fields


def make_set_defaults(cls: type[DeclarativeMessage]) -> SetDefaultsFn:
    """Build set_defaults honoring declarative message config."""

    def set_defaults(self: DeclarativeMessage, address: int | None) -> None:
        if address is not None:
            self.set_address(address)
        priority = cls._priority
        if priority == "low":
            self.set_low_priority()
        elif priority == "high":
            self.set_high_priority()
        elif priority == "firmware":
            self.set_firmware_priority()
        if cls._rtr:
            self.set_rtr()
        else:
            self.set_no_rtr()

    return set_defaults


def make_init(cls: type[DeclarativeMessage], fields: dict[str, Field]) -> InitFn:
    """Build __init__ that seeds field defaults."""

    def __init__(self: DeclarativeMessage, address: int | None = None) -> None:
        Message.__init__(self)
        for field_name, field in fields.items():
            default = field.default
            if isinstance(default, (list, dict, set, bytearray)):
                default = default.copy()
            setattr(self, field_name, default)
        self.set_defaults(address)

    return __init__


def validate_populate(
    self: DeclarativeMessage, priority: int, rtr: bool, data: bytes
) -> None:
    """Run standard populate validations."""
    priority_setting = self._priority
    if priority_setting == "low":
        self.needs_low_priority(priority)
    elif priority_setting == "high":
        self.needs_high_priority(priority)
    elif priority_setting == "firmware":
        self.needs_firmware_priority(priority)

    if self._rtr:
        self.needs_rtr(rtr)
    else:
        self.needs_no_rtr(rtr)

    data_length = self._data_length
    if data_length is not None:
        if data_length == 0:
            self.needs_no_data(data)
        else:
            self.needs_data(data, data_length)


def make_populate(
    cls: type[DeclarativeMessage], fields: dict[str, Field]
) -> PopulateFn:
    """Build populate() from declared fields."""

    def populate(
        self: DeclarativeMessage,
        priority: int,
        address: int,
        rtr: bool,
        data: bytes,
    ) -> None:
        validate_populate(self, priority, rtr, data)
        self.set_attributes(priority, address, rtr)
        for field_name, field in fields.items():
            setattr(self, field_name, field.parse(data))
        post_populate = getattr(self, "_post_populate", None)
        if post_populate is not None:
            post_populate(data)

    return populate


def make_populate_no_fields(cls: type[DeclarativeMessage]) -> PopulateFn:
    """Build populate() for messages with no declared fields."""

    def populate(
        self: DeclarativeMessage,
        priority: int,
        address: int,
        rtr: bool,
        data: bytes,
    ) -> None:
        validate_populate(self, priority, rtr, data)
        self.set_attributes(priority, address, rtr)

    return populate


def serializable_fields(fields: dict[str, Field]) -> list[tuple[str, Field]]:
    """Return fields included in data_to_binary in declaration order."""
    return [(name, field) for name, field in fields.items() if field.serializable]


def make_data_to_binary_no_fields(cls: type[DeclarativeMessage]) -> DataToBinaryFn:
    """Build data_to_binary() for messages with no serializable fields."""

    def data_to_binary(self: DeclarativeMessage) -> bytes:
        return bytes([cls._command_code])

    return data_to_binary


def make_data_to_binary(
    cls: type[DeclarativeMessage], fields: dict[str, Field]
) -> DataToBinaryFn:
    """Build data_to_binary() from serializable fields."""

    serializable = serializable_fields(fields)

    def data_to_binary(self: DeclarativeMessage) -> bytes:
        result = bytes([cls._command_code])
        for field_name, field in serializable:
            value = getattr(self, field_name, field.default)
            result += field.serialize(value)
        return result

    return data_to_binary


def make_to_json_basic(
    cls: type[DeclarativeMessage], fields: dict[str, Field]
) -> ToJsonBasicFn:
    """Build to_json_basic() including declared fields."""

    def to_json_basic(self: DeclarativeMessage) -> dict[str, Any]:
        payload = Message.to_json_basic(self)
        for field_name, field in fields.items():
            value = getattr(self, field_name, field.default)
            payload[field_name] = field.to_json_value(value)
        return payload

    return to_json_basic


def make_to_json(cls: type[DeclarativeMessage], fields: dict[str, Field]) -> ToJsonFn:
    """Build to_json() from to_json_basic()."""

    def to_json(self: DeclarativeMessage) -> str:
        return json.dumps(self.to_json_basic())

    return to_json
