---
id: "000212"
title: spezi check runs no convention check on a copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_runs_no_convention_check_on_a_copy
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi check runs no convention check on a copy

`spezi check` must not run the checks of the conventions on the rules of the copies. It only reads them (spec 000211).

Reason: The repository of a copy checks its own rules. The project cannot fix them.

Test: `tests/checks/test_check.py`.
