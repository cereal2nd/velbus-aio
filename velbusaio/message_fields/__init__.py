"""Field descriptors for declarative Velbus message definitions.

This package provides a declarative way to define message structures,
eliminating boilerplate in populate() and data_to_binary() methods.
"""

from __future__ import annotations

from velbusaio.message_fields._types import DeclarativeMessageHooks
from velbusaio.message_fields.declarative import DeclarativeMessage
from velbusaio.message_fields.field import Field
from velbusaio.message_fields.fields_basic import (
    BitField,
    ByteField,
    ComputedField,
    MappedField,
    RawTailField,
)
from velbusaio.message_fields.fields_channel import (
    BlindChannelField,
    BlindStatusField,
    ChannelField,
    ChannelIndexField,
    ChannelsField,
)
from velbusaio.message_fields.fields_integer import Int16Field, Int24Field, Int32Field
from velbusaio.message_fields.fields_text import (
    HalfDegreeField,
    StringField,
    TemperatureField,
)

__all__ = [
    "BitField",
    "BlindChannelField",
    "BlindStatusField",
    "ByteField",
    "ChannelField",
    "ChannelIndexField",
    "ChannelsField",
    "ComputedField",
    "DeclarativeMessage",
    "DeclarativeMessageHooks",
    "Field",
    "HalfDegreeField",
    "Int16Field",
    "Int24Field",
    "Int32Field",
    "MappedField",
    "RawTailField",
    "StringField",
    "TemperatureField",
]
