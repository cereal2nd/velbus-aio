# Architecture decision records

One short record per decision that shapes the library.

| ADR                                               | Decision                                           | Summary                                                                                                      | Status   |
| ------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | -------- |
| [0001](0001-command-binding-from-module-specs.md) | Bind command bytes per module type from the spec   | `@register()` catalogs classes by name; each spec's `CommandToClass` plus `global.json` binds bytes to them. | Accepted |
| [0002](0002-json-module-specs.md)                 | Describe modules in JSON specs                     | One JSON file per module type; subclass `Module` only when data cannot express the behaviour.                | Accepted |
| [0003](0003-declarative-message-fields.md)        | Declare message layouts as fields                  | New messages declare byte-offset fields on `DeclarativeMessage`; parsing code is generated.                  | Accepted |
| [0004](0004-ha-entity-vs-config-page.md)          | Split HA entities and config page on memory writes | Bus messages may be entities; EEPROM writes are config page only. One write surface each.                    | Accepted |
| [0005](0005-separate-bus-backends.md)             | Separate raw and Manager bus backends              | The DSN selects the backend; transport behaviour belongs there, not in the controller.                       | Accepted |
| [0006](0006-command-effects.md)                   | Translate commands for Manager through effects     | Outbound messages need `command_effect()` and a mapping to work on `manager://`.                             | Accepted |
| [0007](0007-calendar-versioning-and-release.md)   | Calendar versions, publish from GitHub releases    | `YYYY.MM.INC0` via `bumpver`; a GitHub release publishes to PyPI.                                            | Accepted |

## Writing one

1. Copy [template.md](template.md) to `NNNN-short-title.md` with the next number.
2. Keep it to about a page: the problem, the choice, and what follows from it.
3. Add a row to the table above, with a one-line summary.

## Status

- **Proposed**: written, not yet confirmed by a maintainer.
- **Accepted**: in force.
- **Superseded by NNNN**: replaced. Keep the file and link the newer record.

Do not rewrite an accepted decision; supersede it.
