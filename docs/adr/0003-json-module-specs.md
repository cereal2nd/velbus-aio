# 0003. Describe modules in JSON specs

- Status: Proposed
- Date: 2024-10-21 (commit `97a1c68`; recorded 2026-12-28)

## Context

Velbus has many module types that differ mostly in data: channels, supported
commands and memory layout. One class per module type would repeat code.

## Decision

Keep one JSON file per module type in `velbusaio/module_spec/`, plus
`global.json` for what all modules share. `Module` reads it at run time.
Subclass `Module` only for behaviour that data cannot express (`VmbDali`).

## Consequences

- Most new modules need no Python code.
- Specs are not type-checked, so `scripts/parse_specs.py` validates them in
  pre-commit.
- Specs ship as package data.
