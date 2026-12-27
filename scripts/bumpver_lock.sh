#!/bin/sh
# bumpver pre-commit hook: keep uv.lock in step with the new version, otherwise
# `uv sync --locked` fails in CI.
set -eu
uv lock
git add uv.lock
