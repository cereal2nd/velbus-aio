# 0006. Separate raw and Manager bus backends

- Status: Proposed
- Date: 2026-11-18 (commit `a245c78`; recorded 2026-12-28)

## Context

Besides a direct serial or TCP link, the library has to work through Signum
Manager, which offers things, properties and actions over REST and WebSocket
instead of bus frames.

## Decision

`Velbus` holds one `VelbusBusBackend`, chosen from the DSN: `manager://` selects
`ManagerBackend`, everything else `RawBusBackend`. Both feed the same `Module`
and channel objects.

## Consequences

- Consumers use one API for both.
- Features must be considered for both backends; some exist on only one, such as
  `sync_clock` and module memory access on the raw bus.
- New transport behaviour belongs in a backend, not in the controller.

See [bus.md](../bus.md) and [manager.md](../manager.md).
