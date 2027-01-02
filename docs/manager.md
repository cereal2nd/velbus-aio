# Signum Manager backend

How `velbus-aio` drives a Velbus installation through **Signum Manager** (Velbus
Signum hardware or compatible) instead of a raw serial, TCP, or TLS bus link.

Signum exposes a **REST API v2** plus a **push WebSocket** on port **4201** (plain
HTTP in current integrations). The library mirrors the same `Velbus` controller
API that integrators already use for direct bus access; only the transport and
discovery path change.

## Connecting

| Connection setting               | Example                              | Notes                                                  |
| -------------------------------- | ------------------------------------ | ------------------------------------------------------ |
| `manager://host:port`            | `manager://192.168.1.9:4201`         | Manager REST + WebSocket                               |
| `manager://host:port/gateway-id` | `manager://192.168.1.9:4201/GWLOCAL` | Bind this controller to the gateway with this ID       |
| `access_token` kwarg             | Bearer token                         | Optional; required when the manager enforces auth      |
| `session` kwarg                  | `aiohttp.ClientSession`              | Optional; share a session with Home Assistant or tests |

When `Velbus` is constructed with a `manager://` DSN, `controller.py` sets
`_backend` to a `ManagerBackend` instead of `RawBusBackend` (direct bus):

```python
controller = Velbus(
    "manager://192.168.1.9:4201",
    session=my_session,
    access_token="…",
)
await controller.connect()
await controller.start()
```

Public exports live in `velbusaio.bus.manager`: `ManagerBackend`, `ManagerClient`,
`VelbusManagerError`.

### Choosing a bus

For a bus picker, call `ManagerClient.get_gateways()` before connecting a
controller. Display each gateway's `name` and store its `id` as the selection.
A gateway can be renamed.

```python
from velbusaio.bus.manager import ManagerClient
from velbusaio.controller import Velbus

client = ManagerClient(host, port, session=my_session, access_token=token)
try:
    gateways = await client.get_gateways()
finally:
    await client.close()

choices = {
    gateway["id"]: gateway.get("name") or gateway["id"]
    for gateway in gateways
    if gateway.get("id")
    and (gateway.get("type") == "velbusgateway" or gateway.get("isLocalGateway"))
}
```

Create one controller per selected gateway. Append the selected ID as one
percent-encoded path segment to the Manager DSN. Each controller exposes its
own modules, channels and connection state.

```python
from urllib.parse import quote

manager_dsn = "manager://192.168.1.9:4201"
gateway_dsn = f"{manager_dsn}/{quote(selected_id, safe='')}"
controller = Velbus(
    gateway_dsn,
    session=my_session,
    access_token=token,
)
try:
    await controller.connect()
    await controller.start()
    # Use the controller for this bus.
finally:
    await controller.stop()
```

With no gateway path, both `manager://host:port` and `manager://host:port/`
keep automatic selection. The controller prefers the local gateway, then the
first Velbus gateway. If the ID in the path is missing from discovery,
`connect()` raises `VelbusConnectionFailed`.
After connection, `controller.manager_backend.gateway_id` gives the selected ID.

## Architecture

```mermaid
flowchart TB
    app[Consumer e.g. Home Assistant]
    velbus[Velbus controller]
    backend[ManagerBackend]
    client[ManagerClient]
    translator[ManagerCommandTranslator]
    mapping[mapping.py]
    mgr[(Signum Manager<br/>REST + WS)]
    mod[Module / Channel]

    app --> velbus
    velbus --> backend
    backend --> client
    backend --> translator
    backend --> mapping
    client <-->|HTTP / WS| mgr
    backend --> mod
    translator --> client
    mapping --> mod
    velbus -- send Message --> backend
    mod -- callbacks --> app
```

| Module                     | File                                | Responsibility                                                        |
| -------------------------- | ----------------------------------- | --------------------------------------------------------------------- |
| `ManagerClient`            | `velbusaio/bus/manager/client.py`   | aiohttp REST calls and resilient WebSocket loop                       |
| `ManagerBackend`           | `velbusaio/bus/manager/backend.py`  | Gateway selection, installation snapshot, thing-id maps, live updates |
| `ManagerCommandTranslator` | `velbusaio/bus/manager/commands.py` | Outbound `Message` → Signum actions/properties                        |
| Mapping helpers            | `velbusaio/bus/manager/mapping.py`  | Signum property names ↔ velbusaio channel/property update dicts       |
| `VelbusManagerError`       | `velbusaio/bus/manager/errors.py`   | HTTP/transport failures (401 → `VelbusAuthenticationFailed`)          |

The controller delegates `connect`, `start`, `stop`, `scan`, `send`,
`is_connected`, and `sync_clock` to `ManagerBackend` when Signum mode is active.
`Module.set_memo_text` also routes through the backend when present.

## Lifecycle

```mermaid
sequenceDiagram
    participant V as Velbus
    participant B as ManagerBackend
    participant C as ManagerClient
    participant M as Signum Manager

    V->>B: connect()
    B->>C: get_gateways()
    C->>M: GET /velbus/api/v2/gateways
    M-->>C: gateways JSON
    B->>B: select requested or default gateway
    B->>C: run_websocket()
    C->>M: WS /velbus/api/v2/ws
    B->>B: _set_manager_available(True)

    V->>B: start()
    B->>B: _apply_snapshot()
    B->>V: notify_scan_complete(modules)

    Note over V,M: Runtime: propertyStatus / gatewayStatus on WS
    V->>B: send(Message)
    B->>B: ManagerCommandTranslator.send()
    B->>C: invoke_action / set_property
    C->>M: REST POST/PUT

    V->>B: stop()
    B->>C: close() (stop WS + session)
```

### `connect()`

1. `GET /gateways` — failure becomes `VelbusConnectionFailed`; HTTP 401 fires
   auth-failed callbacks and raises `VelbusAuthenticationFailed`.
2. Select the requested ID when supplied. Automatic selection prefers the local
   gateway and falls back to the first Velbus gateway.
3. Record `gateway_id` and initial Velbus link state from gateway `state`
   (`Connected` → bus up).
4. Start the WebSocket task and wait up to 5s for the first successful connect.

### `start()`

Runs `_apply_snapshot()` once, then calls `Velbus.notify_scan_complete` with the
current module address set — the Signum equivalent of finishing a bus scan
without walking addresses 1–254.

### `scan()`

Invokes gateway action `Quickupdate` (bus scan plus memory-map read for names),
polls `GET /things/{gatewayId}/actions` until the manager’s action queue is idle
(or times out after ten minutes), refreshes the snapshot, and notifies scan-complete
again. Stale modules that disappear from the actor list are removed via
`Velbus.remove_stale_module`.

### Connection semantics

`ManagerBackend.is_connected` is **true** only when both:

- the manager is considered available (WebSocket up, or recovered after disconnect), and
- the gateway reports Velbus bus state `Connected` (`gatewayStatus` WebSocket messages).

Disconnecting the WebSocket marks the manager unavailable. A controller bound
to a specific gateway rechecks its ID on reconnect and refreshes the inventory
if discovery was started. If the ID is missing, the controller stays offline
and retries with the same ID.

## ManagerClient (REST and WebSocket)

Base URL pattern:

- REST: `http://{host}:{port}/velbus/api/v2{path}`
- WebSocket: `ws://{host}:{port}/velbus/api/v2/ws`

| Method                                      | Signum endpoint                                    | Use in velbus-aio                      |
| ------------------------------------------- | -------------------------------------------------- | -------------------------------------- |
| `get_gateways()`                            | `GET /gateways`                                    | Pick gateway at connect                |
| `get_actors(gateway_id)`                    | `GET /gateways/{id}/actors?includeProperties=true` | Installation snapshot                  |
| `get_thing(thing_id)`                       | `GET /things/{id}`                                 | Units of counters                      |
| `invoke_action(thing_id, name, inputs)`     | `POST /things/{id}/actions/{name}`                 | Relays, dimmers, covers, thermostat, … |
| `set_property(thing_id, prop, value)`       | `PUT /things/{id}/properties/{prop}`               | LED state                              |
| `get_running_actions(thing_id)`             | `GET /things/{id}/actions`                         | Wait for Quickupdate to finish         |
| `wait_for_gateway_actions_idle(gateway_id)` | Polls `get_running_actions`                        | Used after `Quickupdate`               |
| `gateway_action(gateway_id, name)`          | Same as `invoke_action` on gateway id              | `Quickupdate` on `scan()`              |

The WebSocket loop reconnects with exponential backoff (1s → 30s cap), 30s
heartbeat, until `stop_websocket()` / `close()` sets the stop event. Each JSON
text frame is passed to the backend’s `on_message` callback.

With an explicit gateway, each WebSocket connection requests `?gatewayId=<id>`,
including on reconnect. The backend also checks the gateway or thing ID in
incoming messages so it can use an older Manager with an unfiltered feed.
When configured, the client sends the bearer token on REST requests and on
the WebSocket handshake.

## Installation snapshot (`_apply_snapshot`)

Protected by `_snapshot_lock` to avoid overlapping full reads.

For each actor with `type == "velbusmodule"`:

1. **Type** — `manager_module_type_to_code(moduleType)` maps Signum names to velbus
   type codes via `MODULE_DIRECTORY` (with `_` → `-` normalisation and overrides
   such as `VMBDMI_R` → `VMBDMI-R`). Unknown types are skipped with a warning.
2. **New module** — `Velbus.add_module` with serial and build year/week from
   `parse_build_number`. Sub-addresses from `subAddresses` feed
   `add_submodules` when not `0xFF`.
3. **Naming** — module display name from Signum `name`.
4. **Thing IDs** — `actor["id"]` → `_module_things[address]`; each channel’s
   `id` → `_channel_things[(address, channel_num)]` and reverse
   `_thing_channels[thing_id]`.
5. **Channel numbers** — `find_signum_channel` looks up the velbusaio channel.
   `CHANNEL_REMAPS` corrects the numbers per type: the temperature sensor and
   thermostat outputs of VMBGP- and VMBGPO-type panels are one higher in the Velbus
   spec. Some modules number their push buttons and their other channels both from 1
   (VMB1RY and VMB4RY relays, VMB1TS sensor), so a Signum `Pushbutton` only matches a
   button.
6. **Channel load** — `Module.load_from_manager(channels)` builds default channels,
   applies Signum channel names, marks channels loaded (no EEPROM walk).
7. **Initial state** — channel `properties` → `map_properties_to_update` →
   `module._update_channel`; module-level properties → `map_module_properties` →
   `_update_property`. Dimmer `Brightness` seeds
   `ManagerCommandTranslator._last_brightness` for `RestoreDimmerMessage`.
8. **Counters** — the snapshot has no units, so `get_thing` reads them for each
   counter with `CounterEnabled`. This happens last, because it takes a request per
   counter. Without a known unit (kWh, Wh, m³ or l) a counter stays a normal input.

Addresses present locally but missing from the snapshot are pruned.

## Live updates (WebSocket)

| `messageType`    | Handler                   | Effect                                                                 |
| ---------------- | ------------------------- | ---------------------------------------------------------------------- |
| `propertyStatus` | `_handle_property_status` | Resolve `thingId` to channel or module; apply same mapping as snapshot |
| `gatewayStatus`  | `_handle_gateway_status`  | Update `_bus_connected` from nested `data.state`                       |
| `actorStatus`    | —                         | Logged at debug only                                                   |

`propertyStatus` drives the same channel/property update path as the snapshot,
so integrators keep using module/channel callbacks without parsing bus frames.

## Outbound commands (`command_effect` + `ManagerCommandTranslator`)

`Velbus.send(msg)` eventually calls `ManagerBackend.send` → `translator.send(msg)`.
Each supported command message implements `command_effect()` in its own module
(see `velbusaio/command_effects.py` for transport-neutral types). The translator
calls `apply_command_effect()` in `bus/manager/effects.py` to map those effects to
Signum REST actions and properties.

### Bus-only messages (silently ignored)

These have no Manager API equivalent; the translator returns without a REST call:

`ModuleStatusRequestMessage`, `ModuleTypeRequestMessage`, memory read messages,
`ChannelNameRequestMessage`, `CounterStatusRequestMessage`, clock/date/DST setters,
`MemoTextMessage` (memo text uses `ManagerBackend.set_memo_text` + `SetMemoText`
action instead).

### Supported translations (summary)

| Velbus message family                             | Signum action / property                                                                               |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| `PushButtonStatusMessage`                         | `Press`                                                                                                |
| Switch relay on/off                               | `On` / `Off`                                                                                           |
| `SetDimmerMessage` / `SetDimmerMessage2`          | `Brightness` (+ optional `DimmerSpeed`; direct `0–100%` from `Dimmer` or scaled from raw bus messages) |
| `RestoreDimmerMessage`                            | `Brightness` at last non-zero level (default 100)                                                      |
| Cover up/down/off/position                        | `Open` / `Close` / `Stop` / `Position`                                                                 |
| Forced on/off, inhibit and their cancels          | `ForcedOn` / `ForcedOff` / `Inhibit` with `DurationDelay`, `Cancel…`                                   |
| LED messages                                      | `PUT` property `Led` (`On`, `Off`, `Slow`, `Fast`, `VeryFast`)                                         |
| `SetTemperatureMessage`                           | `CurrentTemperature` on the temperature sensor, in steps of 0.5 degrees                                |
| Thermostat mode switches                          | `SwitchToComfortMode`, etc. on the temperature sensor                                                  |
| `TempSetHeatingMessage` / `TempSetCoolingMessage` | `HeatingMode` / `CoolingMode` on the temperature sensor                                                |
| `SelectProgramMessage`                            | module action `SelectProgram` with `ActiveProgram` `None`, `Program1`, `Program2` or `Program3`        |

The Manager answers `201` to an action with a missing or invalid input too, and then
drops it. `FakeManager.dropped` in the tests shows such calls.

The forced actions are named after the bus commands. For blinds these are crossed:
`ForcedOff` forces up and `ForcedOn` forces down.

Unknown message types are logged at debug and dropped.

Thing lookup uses `_channel_things[(address, channel)]` built during snapshot;
if no thing id exists, the send is skipped.

## Inbound property mapping (`mapping.py`)

`map_properties_to_update(channel, properties)` turns Signum JSON properties into
the internal keys `Module._update_channel` expects, for example:

| Signum property                                       | velbusaio update keys (examples)                                                         |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `On`                                                  | `on`                                                                                     |
| `Brightness`                                          | `state` (dimmer: `0–100%` stored directly; Signum already translates logarithmic curves) |
| `Position`                                            | `position`                                                                               |
| `Up` / `Down` / `Halt`                                | cover `state` codes                                                                      |
| `Pressed` / `Released` / `LongPressed`                | button `closed`, `on`, `long`                                                            |
| `Led`                                                 | `led_state`                                                                              |
| `Temperature`, `TargetTemperature`, `TemperatureMode` | climate fields                                                                           |
| `LedPwmColor`                                         | `red`, `green`, `blue`, `white`, `brightness`, `is_on`                                   |
| Sensor values                                         | `cur`                                                                                    |

`map_counter_properties` turns `ActualCounter` and `TotalCounter` into the `rate` and
`total` of a `ButtonCounter`. The Manager has already converted the pulses.

`map_override_properties` handles forced and inhibit. Modules use different properties
for the same state, and each message carries only one of them, so the backend keeps the
last value of each:

| State              | Relays and dimmers                 | Blinds                                |
| ------------------ | ---------------------------------- | ------------------------------------- |
| Inhibited          | `Inhibit`                          | `Inhibit`, `InhibitUp`, `InhibitDown` |
| Forced on, or up   | `Forced`, `ForcedUp`               | `ForcedUp`                            |
| Forced off or down | `Disabled`, `Locked`, `ForcedDown` | `ForcedDown`                          |

The Manager does not report this state for VMB4RY, VMBGP1-20, VMBGP2-20, VMBGP4-20 and
VMBGP4PIR-20. There it follows the commands that velbusaio sends.

`map_module_properties` handles module-level keys such as `LightSensorValue` and
`Program`.

## Differences from serial / TCP / TLS bus mode

| Topic            | Direct bus                             | Signum Manager                                              |
| ---------------- | -------------------------------------- | ----------------------------------------------------------- |
| Discovery        | `PacketHandler.scan()` probes 1–254    | `get_actors` snapshot; `scan()` runs `Quickupdate`          |
| Inbound traffic  | Parsed Velbus frames → `PacketHandler` | WebSocket `propertyStatus`                                  |
| Outbound traffic | Raw frames on the wire                 | REST actions/properties                                     |
| Module load      | Cache, EEPROM, status requests         | `load_from_manager` — names + loaded flags, no memory panel |
| `sync_clock`     | Supported on bus                       | `VelbusNotSupported`                                        |
| `is_connected`   | Protocol connected                     | Manager WS **and** gateway bus `Connected`                  |
| Authentication   | TLS / Velbus auth on gateway port      | Optional Bearer token on Manager API                        |

Limitations of Manager mode: no EEPROM configuration UI path, emulated dimmer restore level, plain HTTP on 4201.

## Testing and parity tooling

| Asset               | Location                            | Purpose                                                                          |
| ------------------- | ----------------------------------- | -------------------------------------------------------------------------------- |
| `FakeManager`       | `tests/bus/manager/fake_manager.py` | In-process aiohttp server mimicking v2 routes + WS broadcast                     |
| `installation.json` | `tests/bus/manager/`                | Static gateway/module/channel fixture                                            |
| `House`             | `tests/bus/manager/house.py`        | Modules in the shape of a real Manager response, with a connected controller     |
| Unit tests          | `tests/bus/manager/test_*.py`       | Client, backend, commands, mapping, parity                                       |
| `manager_parity.py` | `scripts/manager_parity.py`         | Compare entity unique-id keys between `tls://` and `manager://` on live hardware |

Run Signum tests from the package root, for example:

```bash
pytest tests/bus/manager/
```

## Extending the integration

- **New module types** — ensure `moduleType` strings resolve in `manager_module_type_to_code`; add overrides in `mapping._TYPE_NAME_OVERRIDES` if Signum naming diverges.
- **Channel ID mismatches** — populate `CHANNEL_REMAPS[module_type_code][signum_id] = velbus_channel`.
- **New Signum properties** — extend `map_properties_to_update` or `map_module_properties`.
- **New outbound Velbus commands** — implement `command_effect()` on the message, map the effect in `bus/manager/effects.py`, add the action with its inputs to `FakeManager` and cover it in `tests/bus/manager/test_commands.py`.
