# 0003. Declare message layouts as fields

- Status: Accepted
- Date: 2026-07-20 (commit `133de46`; recorded 2026-12-28)

## Context

Every message class hand-wrote `populate` and `data_to_binary`. The code was
repetitive, hard to compare with the protocol manuals and easy to get wrong.

## Decision

`DeclarativeMessage` subclasses declare each value as a field with a byte offset,
and the parsing and serialising methods are generated. A class can still define
either method itself for layouts that fields cannot express.

## Consequences

- A message reads close to its protocol table.
- Generated methods are harder to step through in a debugger.
- Older classes may still subclass `Message`; use fields for new ones.
