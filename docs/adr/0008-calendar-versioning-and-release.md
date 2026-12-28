# 0008. Calendar versions, publish from GitHub releases

- Status: Proposed
- Date: 2023-05-05 (versioning, commit `1607555`), 2026-11-07 (publishing, commit
  `a9f3831`); recorded 2026-12-28

## Context

Releases are frequent and are driven by new module support and Home Assistant
needs, so a version that records when a release was made is more useful than one
that classifies the change.

## Decision

Versions are `YYYY.MM.INC0`, bumped with `bumpver`, which also updates `uv.lock`,
commits, tags and pushes. Publishing a GitHub release builds the package and
uploads it to PyPI with trusted publishing.

## Consequences

- The version number says when, not whether something breaks. Breaking changes
  must be called out in the release notes.
- No PyPI token is stored in the repository.
