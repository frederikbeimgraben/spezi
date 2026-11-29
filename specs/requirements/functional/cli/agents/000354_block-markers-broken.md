---
id: "000354"
title: spezi stops at broken block markers
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
implementation: null
scope:
  - src/spezi/
  - AGENTS.md
---

# spezi stops at broken block markers

The block markers in `AGENTS.md` (spec 000271) are correct when the file holds no marker,
or one begin marker and one end marker after it. Else they are broken. With broken markers,
`spezi check` and `spezi install` must show an error with the line of the first marker that is
out of place. `spezi install` must not change `AGENTS.md`.

Reason: The command cannot find the end of the old block, and a change can delete the text of a
person.

Test: `tests/test_settings.py`.
