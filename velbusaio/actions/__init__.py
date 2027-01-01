"""Action-table helpers for Velbus modules.

Classic relays/dimmers use per-channel 6-byte slots:

  [source_module_address, source_bit, action_code, time1, time2, time3]

Classic blinds (VMB2BLE / VMB1BLS) use per-channel 5-byte slots:

  [source_module_address, source_bit, action_code, time1, time2]

-20 relays use a shared 7-byte table (param4 = subject channel):

  [addr, bit, action_byte, t1, t2, t3, subject_channel]

-20 dimmers/blinds use a shared 6-byte table (subject in param3):

  [addr, bit, action_byte, t1, t2, t3]

Input modules use a shared 5-byte linked-button table:

  [addr, bit, action, time/param1, channel_param]

where channel_param is either a bit mask (classic pushbuttons) or a
channel number (glass panels / -20 inputs). Unused slots are 0xFF.
"""

from __future__ import annotations

from velbusaio.actions._constants import Layout, SubjectEncoding
from velbusaio.actions.build import build_action_tables, reserved_ranges
from velbusaio.actions.catalog import (
    action_label,
    bit_to_channel,
    channel_to_bit,
    iter_action_options,
    load_action_catalog,
    resolve_action_code,
)
from velbusaio.actions.slot import ActionSlot
from velbusaio.actions.table import ActionTable

__all__ = [
    "ActionSlot",
    "ActionTable",
    "Layout",
    "SubjectEncoding",
    "action_label",
    "bit_to_channel",
    "build_action_tables",
    "channel_to_bit",
    "iter_action_options",
    "load_action_catalog",
    "reserved_ranges",
    "resolve_action_code",
]
