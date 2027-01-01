"""Declarative base class for Velbus messages."""

from __future__ import annotations

from typing import Any, ClassVar

from velbusaio.command_registry import CommandRegistryError, commandRegistry
from velbusaio.message import Message
from velbusaio.message_fields._builders import (
    collect_fields,
    install_generated_method,
    make_data_to_binary,
    make_data_to_binary_no_fields,
    make_init,
    make_populate,
    make_populate_no_fields,
    make_set_defaults,
    make_to_json,
    make_to_json_basic,
    serializable_fields,
)
from velbusaio.message_fields._types import DeclarativeMessageHooks
from velbusaio.message_fields.field import Field


class DeclarativeMessage(Message):
    """Base class for declaratively defined Velbus messages.

    :meth:`__init_subclass__` synthesizes hook methods with typed factory builders.
    """

    _command_code: ClassVar[int]
    _module_types: ClassVar[list[str] | None] = None
    _priority: ClassVar[str | None] = "low"
    _rtr: ClassVar[bool] = False
    _data_length: ClassVar[int | None] = None
    _auto_register: ClassVar[bool] = False
    _generates_data_to_binary: ClassVar[bool] = True
    _generates_to_json: ClassVar[bool] = False

    _declarative_fields: ClassVar[dict[str, Field]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Configure generated methods and optional registry hooks."""
        super().__init_subclass__(**kwargs)

        fields = collect_fields(cls)
        cls._declarative_fields = fields

        if cls._auto_register and hasattr(cls, "_command_code"):
            module_types = cls._module_types
            if not module_types:
                raise CommandRegistryError(
                    f"{cls.__name__} has _auto_register enabled but no _module_types"
                )
            for module_type in module_types:
                commandRegistry.register_command(cls._command_code, cls, module_type)

        if "__init__" not in cls.__dict__ and fields:
            install_generated_method(cls, "__init__", make_init(cls, fields))

        if "set_defaults" not in cls.__dict__:
            install_generated_method(cls, "set_defaults", make_set_defaults(cls))

        if "populate" not in cls.__dict__:
            if fields:
                install_generated_method(cls, "populate", make_populate(cls, fields))
            else:
                install_generated_method(cls, "populate", make_populate_no_fields(cls))

        if (
            "data_to_binary" not in cls.__dict__
            and cls._generates_data_to_binary
            and hasattr(cls, "_command_code")
        ):
            if serializable_fields(fields):
                install_generated_method(
                    cls, "data_to_binary", make_data_to_binary(cls, fields)
                )
            else:
                install_generated_method(
                    cls,
                    "data_to_binary",
                    make_data_to_binary_no_fields(cls),
                )

        if cls._generates_to_json:
            if "to_json_basic" not in cls.__dict__:
                install_generated_method(
                    cls, "to_json_basic", make_to_json_basic(cls, fields)
                )
            if "to_json" not in cls.__dict__:
                install_generated_method(cls, "to_json", make_to_json(cls, fields))

        assert issubclass(cls, DeclarativeMessageHooks)
