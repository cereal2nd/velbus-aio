# 0001. Record architecture decisions

- Status: Accepted
- Date: 2026-12-28

## Context

The reasons behind the library's structure were only in commit messages and
people's heads. Contributors and AI agents had to guess, and could undo a choice
without knowing it was one.

## Decision

Keep short architecture decision records in `docs/adr/`, numbered in order.

## Consequences

A change that alters a recorded decision adds a new record and marks the old one
superseded. The pull request template asks whether a record is needed.
