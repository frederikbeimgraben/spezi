---
id: "000213"
title: spezi check prints the errors before the warnings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_prints_the_errors_before_the_warnings
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi check prints the errors before the warnings

`spezi check` must print one line for each error, then one line for each warning (spec 000093).

Reason: The errors are more important, so the reader sees them first.

Test: `tests/checks/test_check.py`.
