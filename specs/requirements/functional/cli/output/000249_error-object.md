---
id: "000249"
title: An error object has four keys
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/ui/test_json.py:test_check_gives_errors_as_objects
implementation:
  - src/spezi/ui/data.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error object has four keys

An error object and a warning object of the JSON output (spec 000080) must hold four keys.
These are `file`, `line` (a whole number from 1), `message` and `rule` (the named rule, in the form that the message uses (spec 000403)). A part that the error line does not have must be `null`.

Reason: A script reads each finding in the same way.

Test: `tests/ui/test_json.py`.
