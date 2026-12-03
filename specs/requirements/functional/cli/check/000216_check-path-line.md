---
id: "000216"
title: An error of a folder names only the path
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/checks/test_check.py:test_an_error_of_a_folder_names_only_the_path
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error of a folder names only the path

An error of a folder or of a file that is not there must start with `<path>: `, without a line.

Reason: A folder or a file that is not there has no line.

Test: `tests/checks/test_check.py`.
