"""Shared typing aliases and protocols for declarative messages."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from velbusaio.message_fields.declarative import DeclarativeMessage

type PopulateFn = Callable[[DeclarativeMessage, int, int, bool, bytes], None]
type SetDefaultsFn = Callable[[DeclarativeMessage, int | None], None]
type InitFn = Callable[[DeclarativeMessage, int | None], None]
type DataToBinaryFn = Callable[[DeclarativeMessage], bytes]
type ToJsonBasicFn = Callable[[DeclarativeMessage], dict[str, Any]]
type ToJsonFn = Callable[[DeclarativeMessage], str]


@runtime_checkable
class DeclarativeMessageHooks(Protocol):
    """Method surface installed (or inherited) on declarative message subclasses."""

    def populate(self, priority: int, address: int, rtr: bool, data: bytes) -> None:
        """Parse an inbound frame into declarative fields."""

    def set_defaults(self, address: int | None) -> None:
        """Apply configured priority, RTR, and address defaults."""

    def data_to_binary(self) -> bytes:
        """Serialize declared fields to Velbus payload bytes."""

    def to_json_basic(self) -> dict[str, Any]:
        """Build JSON-ready dict including declarative field values."""

    def to_json(self) -> str:
        """Serialize the message to a JSON string."""
