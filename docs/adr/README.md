# Architecture decision records

One short record per decision that shapes the library.

| ADR                                               | Decision                                           | Status   |
| ------------------------------------------------- | -------------------------------------------------- | -------- |
| [0001](0001-record-architecture-decisions.md)     | Record architecture decisions                      | Accepted |
| [0002](0002-command-binding-from-module-specs.md) | Bind command bytes per module type from the spec   | Proposed |
| [0003](0003-json-module-specs.md)                 | Describe modules in JSON specs                     | Proposed |
| [0004](0004-declarative-message-fields.md)        | Declare message layouts as fields                  | Proposed |
| [0005](0005-ha-entity-vs-config-page.md)          | Split HA entities and config page on memory writes | Proposed |
| [0006](0006-separate-bus-backends.md)             | Separate raw and Manager bus backends              | Proposed |
| [0007](0007-command-effects.md)                   | Translate commands for Manager through effects     | Proposed |
| [0008](0008-calendar-versioning-and-release.md)   | Calendar versions, publish from GitHub releases    | Proposed |

## Writing one

1. Copy [template.md](template.md) to `NNNN-short-title.md` with the next number.
2. Keep it to about a page: the problem, the choice, and what follows from it.
3. Add a row to the table above.

## Status

- **Proposed**: written, not yet confirmed by a maintainer.
- **Accepted**: in force.
- **Superseded by NNNN**: replaced. Keep the file and link the newer record.

Do not rewrite an accepted decision; supersede it.

Records 0002 to 0008 were written after the fact on 2026-12-28. Their reasoning
is inferred from the code and history, so they stay Proposed until a maintainer
confirms it.
