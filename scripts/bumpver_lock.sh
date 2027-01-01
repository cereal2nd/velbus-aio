#!/bin/sh
# bumpver pre-commit hook: keep uv.lock in step with the new version, otherwise
# `uv sync --locked` fails in CI.
set -eu
# uv progress goes to stderr; bumpver logs hook stderr as ERROR. -q keeps
# success quiet; real failures still print to stderr and fail the script.
uv lock -q
git add uv.lock
