# Class descriptions

The main classes in `velbus-aio` and how they relate. Paths are relative to the
repository root.

## Relationship overview

```mermaid
classDiagram
    class Velbus {
        +connect()
        +start()
        +scan()
        +send(Message)
        +add_module()
        +get_module(addr)
        +get_channels()
        -_modules
        -_submodules
    }
    class VelbusBusBackend {
        <<Protocol>>
        +connect()
        +start()
        +scan()
        +send(Message)
    }
    class VelbusProtocol {
        +data_received()
        +buffer_updated()
        +write_message()
        +connection_made()
        +connection_lost()
    }
    class PacketHandler {
        +handle(RawMessage)
        +scan()
    }
    class CommandRegistry {
        +register_module_commands()
        +has_command()
        +get_command()
    }
    class Module {
        +factory()
        +initialize()
        +load()
        +on_message()
        +is_loaded()
    }
    class BaseItem {
        +update()
        +status_update()
    }
    class Channel
    class Property
    class RawMessage
    class Message {
        +populate()
        +data_to_binary()
    }

    Velbus "1" o-- "1" VelbusBusBackend
    VelbusBusBackend <|.. RawBusBackend
    VelbusBusBackend <|.. ManagerBackend
    RawBusBackend "1" o-- "1" VelbusProtocol
    Velbus "1" o-- "1" PacketHandler
    Velbus "1" o-- "*" Module
    PacketHandler ..> CommandRegistry : lookup
    PacketHandler ..> Module : on_message
    Module "1" o-- "*" Channel
    Module "1" o-- "*" Property
    BaseItem <|-- Channel
    BaseItem <|-- Property
    Message <|-- ModuleTypeMessage
    CommandRegistry ..> Message : maps command to class
    VelbusProtocol ..> RawMessage : frames
```

## Controller layer

### `Velbus` — `velbusaio/controller.py`

The public entry point / controller. Owns the bus backend, the packet handler and
the module map, and is what consumers instantiate.

- **Owns:** a `VelbusBusBackend`, a `PacketHandler`, `_modules` (address →
  `Module`) and `_submodules`.
- **Key methods:** `connect`, `start`, `scan`, `send`, `add_module`,
  `add_submodules`, `get_module`, `get_channels`, `sync_clock`, plus callback
  registration.
- **Connect:** delegates to the backend chosen from the DSN: `manager://` uses
  `ManagerBackend`, everything else `RawBusBackend`. See [bus.md](./bus.md).

### `ScheduledTask` — `velbusaio/controller.py`

Small helper for interval callbacks, used by `add_scheduled_task`.

## Transport / framing layer

### `RawBusBackend` — `velbusaio/bus/raw/backend.py`

Opens a TCP/TLS connection with `asyncio.create_connection` or a serial
connection with `serialx.create_serial_connection` (38400 baud), owns the send
queue and its paced writer task, and reconnects. DSN forms include
`tcp://host:port`, `tls://host:port`, bare `host:port`, and serial /
`esphome://` URLs.

### `ManagerBackend` — `velbusaio/bus/manager/backend.py`

Signum Manager REST/WebSocket backend; see [manager.md](./manager.md).

### `VelbusProtocol` — `velbusaio/protocol.py`

`asyncio.BufferedProtocol` implementing the Velbus wire format. Handles both
read paths (`get_buffer`/`buffer_updated` and `data_received`), frames bytes into
`RawMessage`, and writes outbound frames with `write_message`. Also handles
`connection_made` / `connection_lost`. Queueing, pacing and reconnect live in
`RawBusBackend`.

### `VelbusDiscoveryProtocol` — `velbusaio/discovery.py`

UDP LAN discovery of Signum-style interfaces. Not on the main receive path.

## Packet handling / registry

### `PacketHandler` — `velbusaio/handler.py`

Orchestrates scanning and routes received packets. Holds a reference back to the
`Velbus` controller. `handle()` is the RX router; `scan()` drives module
discovery. Uses `_scanLock` / `_fullScanLock` to protect the module map during a
scan and tracks progress with `_scan_delay_msec` / `_scan_complete`.

### `CommandRegistry` — `velbusaio/command_registry.py`

Maps `(command_byte, module_type) → Message` class. Exposed as the singleton
`commandRegistry`. `MODULE_DIRECTORY` maps module type codes to names. The
`register` decorator catalogs `Message` subclasses by name at import time, and
each module spec's `CommandToClass` binds command bytes to those names. See
[message-registry.md](./message-registry.md).

## Module layer

### `Module` — `velbusaio/module.py`

Represents one bus module (an address, its channels and its properties).

- **Construction:** `factory()` builds the right class (`Module` or a
  specialization) from the module type; `initialize()` loads JSON specs from
  `module_spec/{type:02X}.json` + `global.json` and builds `_message_handlers`.
  Scanning and loading live in `module_scan.py`, message handlers in
  `module_handlers.py`.
- **Loading:** `load()` / `load_from_vlp()` populate channels, properties, name
  and channel names; `is_loaded()` reports completion.
- **Runtime:** `on_message()` dispatches an incoming message to the right handler
  and updates channels/properties.

### `VmbDali` — `velbusaio/module.py`

DALI specialization (types `0x45` / `0x5A`) with placeholder channels, a DALI
settings request, and a custom `on_message`.

## Channel / property layer

### `BaseItem` — `velbusaio/baseItem.py`

Shared base for channels and properties: name handling, optional writer,
`update` and status-callback plumbing.

### `Channel` — `velbusaio/channels/`

Abstract channel with name parts and a `_is_loaded` flag. Subclasses include
`Blind`, `Button`, `ButtonCounter`, `Sensor`, `ThermostatChannel`, `Dimmer`,
`Temperature`, `SensorNumber`, `Relay`, the `EdgeLitFeedback*` classes and
`LedPwmRgb` / `LedPwmRgbw`.

### `Property` — `velbusaio/properties.py`

Module-level entities that are not channels: `PSUPower` / `Voltage` / `Current` /
`Load`, `MemoText`, `SelectedProgram`, `LightValue`, `BusErrorTx` / `BusErrorRx` /
`BusErrorOff`.

Relation: `Module._channels[num]` and `Module._properties[name]` are `BaseItem`
instances; when they have a `_writer` they can send via `Velbus.send`.

## Message layer

### `RawMessage` — `velbusaio/raw_message.py`

Wire-level framed packet (`priority`, `address`, `rtr`, `data`), with `to_bytes`
for transmit.

### `Message` — `velbusaio/message.py`

Abstract typed message: `populate` (bytes → fields), `data_to_binary`
(fields → bytes) and priority / RTR helpers.

### `DeclarativeMessage` — `velbusaio/message_fields.py`

Field-driven `Message` base that auto-generates `populate` / `data_to_binary` via
`__init_subclass__`.

### Concrete messages — `velbusaio/messages/*.py`

One class per command, decorated with `@register()`.
Scan-relevant ones: `ModuleTypeRequestMessage` (RTR probe),
`ModuleTypeMessage` (`0xFF` reply), `ModuleSubTypeMessage`
(`0xB0` / `0xA7` / `0xA6` sub-addresses).

## Supporting

| Piece      | Path                      | Role                                                                  |
| ---------- | ------------------------- | --------------------------------------------------------------------- |
| `VlpFile`  | `velbusaio/vlp_reader.py` | Offline module config from a `.vlp` file (alternative to a bus scan). |
| Exceptions | `velbusaio/exceptions.py` | `VelbusConnectionFailed`, `VelbusConnectionTerminated`.               |
| Constants  | `velbusaio/const.py`      | Frame sizes, priorities, scan timeouts, `SLEEP_TIME`.                 |
