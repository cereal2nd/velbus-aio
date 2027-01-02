---
name: velbus-add-module
description: Adds support for a new Velbus module type to velbus-aio (MODULE_DIRECTORY, module_spec JSON, new messages, tests, validation). Use when asked to support a new or unknown module, or when a scan reports "No module spec for" a type.
---

# Add a Velbus module type

You need the module type byte, the model name and its protocol manual
(`protocol_<module>.pdf` in https://github.com/velbus/moduleprotocol).

```
- [ ] Step 1: Add the type to MODULE_DIRECTORY
- [ ] Step 2: Write the module spec
- [ ] Step 3: Add missing messages and channel support
- [ ] Step 4: Test and validate
```

## Step 1: Register the type

Add `0xNN: "NAME"` to `MODULE_DIRECTORY` in `velbusaio/command_registry.py`.

## Step 2: Write `velbusaio/module_spec/NN.json`

Start from the spec of the closest existing module. Main keys: `Type`,
`Channels`, `CommandToClass`, `Memory`, `Properties`, and `MemoryMapBuild` when
the manual states from which build a memory map applies.

- Do not guess memory addresses. A wrong address means writing the wrong EEPROM
  byte; leave the section out if the manual does not give it.
- `CommandToClass` must list every frame the module transmits that the library
  decodes, and every command the library looks up per module type before sending
  (channel commands, `EF` for channel names, `B3` for program selection). Entries
  in `global.json` are merged in, so do not repeat them.
- Keys are sorted alphabetically (`python3 scripts/parse_specs.py --fix`).

## Step 3: Messages and channels

- New command layout: add a `DeclarativeMessage` with `@register()` in
  `velbusaio/messages/`, then map it in the spec.
- A message that updates state needs a handler in `module_handlers/`.
- An outbound command needs `command_effect()` to work on `manager://`
  ([ADR 0006](../../../docs/adr/0006-command-effects.md)).
- If the Signum Manager type name differs, add it to `_TYPE_NAME_OVERRIDES` in
  `velbusaio/bus/manager/mapping.py`.
- For settings a user can change, follow
  [velbus-ha-surface](../velbus-ha-surface/SKILL.md).

## Step 4: Test and validate

```bash
uv run pytest
uv run mypy velbusaio
uv run python scripts/parse_specs.py
uv run python scripts/validate_command_specs.py
```

Then ask the user to run `/velbus-spec-check`
([skill](../velbus-spec-check/SKILL.md)) to compare the spec with the manual. Manuals contain misprints, so confirm example values against a
second source.
