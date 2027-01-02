# velbus-aio agent guide

`velbus-aio` is an asyncio Python library for the [Velbus](https://www.velbus.eu/)
home automation bus, published on PyPI and used by the Home Assistant Velbus
integration. It talks to a bus directly (serial, TCP, TLS) or through Signum
Manager (REST and WebSocket). Python 3.13 or newer.

## Layout

| Path                                                 | Contents                                                        |
| ---------------------------------------------------- | --------------------------------------------------------------- |
| `velbusaio/controller.py`                            | `Velbus`, the public entry point                                |
| `velbusaio/handler.py`                               | Bus scan and dispatch of incoming frames                        |
| `velbusaio/module*`                                  | `Module`: spec loading, scan loading, message handlers          |
| `velbusaio/messages/`                                | One class per bus command                                       |
| `velbusaio/module_spec/`                             | One JSON file per module type: channels, commands, memory map   |
| `velbusaio/channels/`                                | Channel classes exposed to consumers                            |
| `velbusaio/bus/raw/`                                 | Serial / TCP / TLS backend                                      |
| `velbusaio/bus/manager/`                             | Signum Manager backend                                          |
| `velbusaio/memory.py`, `actions/`, `panel_schema.py` | Module memory (EEPROM) and config panel                         |
| `tests/`                                             | pytest suite                                                    |
| `scripts/`                                           | Spec validation and Manager parity tooling                      |
| `.agents/skills/`                                    | Agent skills, linked into `.claude/skills` and `.cursor/skills` |

Start with [docs/README.md](docs/README.md) for how the pieces fit together.

## Commands

```bash
uv sync --locked --extra dev           # install the versions CI uses
uv run pytest                          # tests
uv run mypy velbusaio                  # strict type check
uv run pre-commit run --all-files      # lint, format, tests, spec validation
uv run python scripts/parse_specs.py   # validate module specs (--fix sorts keys)
uv run python scripts/validate_command_specs.py
```

## Conventions

- The library is fully typed; `mypy velbusaio` must pass in strict mode.
- New messages subclass `DeclarativeMessage` and are decorated with `@register()`.
- A command byte only reaches a class when a module spec maps it in
  `CommandToClass` (see [docs/message-registry.md](docs/message-registry.md)).
- JSON keys in `module_spec/` are sorted alphabetically.
- After changing dependencies in `pyproject.toml`, run `uv lock` and commit the
  result; CI installs with `--locked`.
- Tests live in `tests/`; add or update one with every behaviour change.

## Pitfalls

- A setting that needs an EEPROM write never becomes a Home Assistant entity.
  See the [velbus-ha-surface](.agents/skills/velbus-ha-surface/SKILL.md) skill.
- The published Velbus protocol manuals contain misprints. Check an example
  value against the documented format and a second source before using it in a
  test.
- `MODULE_DIRECTORY` entries without a spec file fail validation.
- The two bus backends behave differently; check `manager://` when changing
  outbound commands or channel updates ([docs/manager.md](docs/manager.md)).

## Ask before

- Running `bumpver`: it commits, tags **and pushes**.
- Connecting to a real bus, including the `velbus-retest` skill. It switches
  nothing on its own, but it is someone's home installation.
- Writing module memory on real hardware.

## Skills

| Skill                                                          | Use it for                                    |
| -------------------------------------------------------------- | --------------------------------------------- |
| [velbus-add-module](.agents/skills/velbus-add-module/SKILL.md) | Supporting a new module type                  |
| [velbus-ha-surface](.agents/skills/velbus-ha-surface/SKILL.md) | Deciding between HA entity and config page    |
| [velbus-spec-check](.agents/skills/velbus-spec-check/SKILL.md) | Comparing module specs with the protocol PDFs |
| [velbus-retest](.agents/skills/velbus-retest/SKILL.md)         | Rescanning a live bus and checking the cache  |

## Architecture decisions

Read [docs/adr/](docs/adr/README.md) before changing how the library is built.
Add a record when you make a choice that is costly to reverse, changes the
public behaviour consumers rely on, or that someone would likely question later.
