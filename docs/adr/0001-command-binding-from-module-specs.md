# 0001. Bind command bytes to message classes per module type, from the module spec

- Status: Accepted
- Date: 2026-07-21 (current form, commit `b7c3f0b`; recorded 2026-12-28)

## Context

A command byte can mean different things on different module types. Binding bytes
in Python decorators, as defaults plus per-module overrides, spread one module's
behaviour over many files.

## Decision

`@register()` only catalogs a message class by name. Each module spec's
`CommandToClass`, merged with `global.json`, binds bytes to class names when the
module is initialised. `CommandRegistry` has no defaults of its own: commands
shared by all modules are listed in `global.json`.

## Consequences

- A module's spec, with `global.json`, lists everything it can decode and every
  command the library looks up before sending to it.
- A new message does nothing until a spec refers to it.
- Shared commands are repeated across specs;
  `scripts/validate_command_specs.py` checks they are complete and consistent.

See [message-registry.md](../message-registry.md).
