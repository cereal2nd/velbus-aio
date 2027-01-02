# 0004. Split Home Assistant entities and config page on memory writes

- Status: Accepted
- Date: 2026-07-27 (commit `67ccf7c`; recorded 2026-12-28)

## Context

Some settings are changed with ordinary bus messages, others only by writing the
module's EEPROM. Entities can be driven by any automation, at any rate, and a
memory write is persistent and riskier.

## Decision

Anything controlled by ordinary bus messages may be a Home Assistant entity.
Anything that needs a module memory write appears only on the config page, behind
advanced mode. A parameter has one write surface, never both.

## Consequences

- Automations cannot write module memory.
- Memory-backed parameters need `ConfigParameter(entity=False)`, a panel schema
  entry and frontend work.

The working checklist is the
[velbus-ha-surface](../../.agents/skills/velbus-ha-surface/SKILL.md) skill.
