---
id: "000217"
title: spezi check exits with 1 for an error
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_passes_after_init
  - tests/checks/test_check.py:test_check_finds_a_rule_without_must
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi check exits with 1 for an error

`spezi check` must exit with 1 when it finds an error, else with 0.

Reason: CI fails on the exit code.

Test: `tests/checks/test_check.py`.
