---
id: "000218"
title: spezi check changes no file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_changes_no_file
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi check changes no file

`spezi check` must not change a file.

Reason: CI and an agent can run the check at each time without a change of the project.

Test: `tests/checks/test_check.py`.
