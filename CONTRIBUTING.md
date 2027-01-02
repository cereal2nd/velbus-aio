# Contributing

You are considering to contribute. Thank you!
This document should get you up and running with your development environment.

## Development environment

1. Clone the repo: `git clone https://github.com/Cereal2nd/velbus-aio`
2. (optional) To keep dependencies from different projects from conflicting,
   it's usually better to install every project in its own Virtual Environment.
   Start by creating a new virtualenv: `python3 -m venv venv`
   This will create a new directory called `venv` (the second `venv` in the command).
   You need to activate the virtual environment every time you open a new shell by running
   `source venv/bin/activate`.
   Your prompt will be prefixed with `(venv)` to indicate the virtual environment is active.

3. Install the development dependencies: `pip install -e ".[dev]"`

   With [uv](https://docs.astral.sh/uv/) you can instead install the exact
   versions CI uses from `uv.lock`: `uv sync --locked --extra dev`.
   If you change the dependencies in `pyproject.toml`, run `uv lock` and commit the result.

4. Prepare your changes

5. Run the tests to check if everything still works as expected: `pytest`

6. Run `pre-commit run --all-files` to check and correct formatting

7. Type-check the library (`mypy.ini` enables strict mode): `mypy velbusaio`

## Further reading

- [AGENTS.md](AGENTS.md): layout, conventions and pitfalls, for people and AI agents
- [Developer documentation](docs/README.md)
- [Architecture decision records](docs/adr/README.md): add one when you change how the library is built
