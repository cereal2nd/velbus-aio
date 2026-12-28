# 0007. Translate commands for Manager through effects

- Status: Proposed
- Date: 2026-11-18 (commit `a245c78`; recorded 2026-12-28)

## Context

Channels send bus messages. Signum Manager takes actions and properties, so the
Manager backend has to know what each message means. Decoding that in the backend
would duplicate message knowledge and tie it to every message class.

## Decision

A message that changes something describes it with `command_effect()`, returning
a transport-neutral dataclass from `command_effects.py`. The Manager backend maps
effects to REST calls in `bus/manager/effects.py`. A channel may also send an
effect directly where no bus message fits.

## Consequences

- A new outbound message needs an effect and a mapping to work on `manager://`;
  without them it is dropped there.
