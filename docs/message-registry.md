# Message & registry system

Velbus commands are identified by a single command byte, but the same byte can
mean different things on different module types. The **command registry** maps an
incoming `(command_byte, module_type)` to the right `Message` subclass, and the
**message classes** know how to parse bytes into fields (`populate`) and fields
back into bytes (`data_to_binary`).

## Overview

```mermaid
flowchart TD
    subgraph reg["Import time: catalog classes by name"]
        M["Message subclass<br/>in velbusaio/messages/*.py"] -- "@register()" --> CAT["MESSAGE_CATALOG<br/>class name -> class"]
    end
    subgraph init["Module.initialize: bind bytes per module type"]
        S["module_spec/XX.json + global.json<br/>CommandToClass"] -- "register_module_commands" --> R["commandRegistry<br/>(module_type, byte) -> class"]
        CAT --> R
    end
    subgraph run["Lookup (runtime, RX)"]
        H["PacketHandler.handle"] -- "has_command(cmd, module_type)" --> R
        R -- "get_command(cmd, module_type)" --> C["Message class"]
        C --> P["msg = command()<br/>msg.populate(priority, addr, rtr, data)"]
        P --> D["module.on_message(msg)"]
    end
```

## The registry

File: `velbusaio/command_registry.py`.

### `MODULE_DIRECTORY`

A `dict[int, str]` mapping module type codes to model names, e.g.
`0x02 → "VMB1RY"`, `0x45 → "VMBDALI"`. It is used to resolve module names and
types, and `scripts/parse_specs.py` requires a spec file for every entry.

### `MESSAGE_CATALOG`

A `dict[str, type[Message]]` of every class decorated with `@register()`, keyed
by class name. The decorator does not bind a command byte.

### `CommandRegistry`

Holds `{module_type -> {command_value -> class}}`. There are no defaults shared
across module types: what a byte means for a module comes only from its spec.

| Method                                                        | Purpose                                                                                                                 |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `register_module_commands(module_type, command_to_class)`     | Binds a spec's `CommandToClass` map. An unknown class name, or two classes for one byte, raises `CommandRegistryError`. |
| `register_command(command_value, command_class, module_name)` | Binds one command to one module type. `module_name` is required and must exist in `MODULE_DIRECTORY`.                   |
| `has_command(command_value, module_type)`                     | True if that module type has the command.                                                                               |
| `get_command(command_value, module_type)`                     | Returns the class, else `None`.                                                                                         |
| `get_command_or_raise(command_value, module_type)`            | As `get_command`, but raises `CommandRegistryError`.                                                                    |

## Adding a message

1. Create the class in `velbusaio/messages/` and decorate it with `@register()`.
2. Add `"<HEX>": "<ClassName>"` to `CommandToClass` in every module spec that
   uses it, or in `module_spec/global.json` if every module does.
3. Run `python3 scripts/parse_specs.py`.

Example (`velbusaio/messages/relay_status.py`, bound as `"FB"` in
`module_spec/02.json`):

```python
@register()
class RelayStatusMessage(RelayChannelStatusMixin, DeclarativeMessage):
    ...
```

The same byte can name a different class in another module's spec, which is how
per-model variants such as `...Message2` are selected.

### Import-time side effects

A class is only in the catalog once its module is imported. Importing the
`velbusaio.messages` package runs `load_all_messages()`
(`velbusaio/messages/_loader.py`), which imports every submodule, so a new file
in that folder is picked up without being listed anywhere.

## The message classes

### `Message` — `velbusaio/message.py`

Abstract base for typed messages. Attributes: `priority`, `address`, `rtr`,
`data`. Contract:

- `populate(priority, address, rtr, data)` — parse a `RawMessage`'s fields into
  attributes (raises `NotImplementedError` if not overridden).
- `data_to_binary()` — serialize attributes back to the wire payload.
- Priority / RTR helpers: `set_low_priority` / `set_high_priority` /
  `set_firmware_priority`, `set_rtr` / `set_no_rtr`, and matching `needs_*`
  validators used inside `populate` (e.g. `needs_low_priority`, `needs_no_rtr`,
  `needs_data`).
- Channel-bit helpers: `byte_to_channels`, `channels_to_byte`, `byte_to_channel`.
- `to_json` / `to_json_basic` / `__str__` for debugging.

`ParserError` is raised by `parser_error` when a frame doesn't match
expectations.

### `DeclarativeMessage` — `velbusaio/message_fields.py`

A `Message` subclass that generates the boilerplate from declared fields. Class
vars configure behavior:

| Class var                                          | Meaning                                                         |
| -------------------------------------------------- | --------------------------------------------------------------- |
| `_command_code`                                    | Command byte for this message.                                  |
| `_module_types`                                    | Module types for auto-registration (with `_auto_register`).     |
| `_priority` / `_rtr` / `_data_length`              | Defaults / validation for the frame.                            |
| `_auto_register`                                   | If True, register in `commandRegistry` via `__init_subclass__`. |
| `_generates_data_to_binary` / `_generates_to_json` | Toggle generated serializers.                                   |

`__init_subclass__` collects the declared `Field` descriptors and auto-generates
`__init__`, `set_defaults`, `populate`, and (optionally) `data_to_binary` /
`to_json`, unless the subclass defines them explicitly.

### Fields — `velbusaio/message_fields.py`

Field descriptors declare how a byte offset maps to a Python attribute, so
subclasses read like a spec. Available field types include: `ByteField`,
`BitField`, `MappedField`, `ComputedField`, `RawTailField`, `ChannelsField`,
`ChannelField`, `ChannelIndexField`, `Int16Field`, `Int24Field`,
`BlindChannelField`, `BlindStatusField`, `TemperatureField`, `StringField`.

Example — a relay status frame declared purely as fields:

```python
class RelayStatusMessage(DeclarativeMessage):
    _command_code = 0xFB
    _data_length = 7
    channel = ChannelField(0)
    disable_inhibit_forced = ByteField(1)
    status = ByteField(2)
    led_status = ByteField(3)
    delay_time = Int24Field(4)
```

Here the generated `populate` reads byte 0 as a channel, bytes 1–3 as single
bytes, and bytes 4–6 as a 24-bit integer.

### Concrete messages — `velbusaio/messages/*.py`

One class per command (sometimes several variants such as `...Message2` /
`...Message20` for newer module generations). Older classes subclass `Message`
directly and implement `populate` / `data_to_binary` by hand; newer ones subclass
`DeclarativeMessage` and declare fields. Both styles register through
`@register()`.

## How it all fits at runtime

```mermaid
sequenceDiagram
    participant H as PacketHandler.handle
    participant R as commandRegistry
    participant C as Message subclass
    participant M as Module

    H->>R: has_command(cmd, module_type)
    R-->>H: True
    H->>R: get_command(cmd, module_type)
    R-->>H: RelayStatusMessage
    H->>C: msg = RelayStatusMessage()
    H->>C: msg.populate(priority, addr, rtr, data)
    C-->>H: parsed message
    H->>M: await on_message(msg)
```

## Key references

| Topic                     | Location                                                                                                                  |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Registry                  | `velbusaio/command_registry.py` — `CommandRegistry`, `commandRegistry`, `register`, `MESSAGE_CATALOG`, `MODULE_DIRECTORY` |
| Runtime lookup            | `velbusaio/handler.py` — `handle` (`has_command` / `get_command`)                                                         |
| Message base              | `velbusaio/message.py` — `Message`, `ParserError`                                                                         |
| Declarative base + fields | `velbusaio/message_fields.py` — `DeclarativeMessage`, `Field` subclasses                                                  |
| Import side effects       | `velbusaio/messages/_loader.py` — `load_all_messages`                                                                     |
| Spec binding              | `velbusaio/module.py` — `initialize`; `velbusaio/module_spec/*.json` — `CommandToClass`                                   |
| Message example           | `velbusaio/messages/relay_status.py` — `RelayStatusMessage`                                                               |
