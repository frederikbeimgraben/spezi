---
id: "000065"
title: spezi check checks the specs
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_passes_after_init
  - tests/checks/test_check.py:test_install_writes_the_index
  - tests/checks/test_check.py:test_check_finds_a_rule_without_must
  - tests/checks/test_check.py:test_check_finds_a_bad_file_name
  - tests/checks/test_check.py:test_check_finds_a_missing_key
  - tests/checks/test_check.py:test_check_finds_a_stale_index
  - tests/checks/test_check.py:test_check_finds_a_file_outside_the_kind_folders
  - tests/checks/test_check.py:test_check_finds_an_old_diagram_type
  - tests/checks/test_check.py:test_check_finds_front_matter_that_is_no_yaml
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi check checks the specs

`spezi check` must run every check of the conventions on the specs of the project.

Reason: CI and an agent run the same check with one command.

Test: `tests/checks/test_check.py`.
