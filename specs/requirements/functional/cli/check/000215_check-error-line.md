---
id: "000215"
title: An error line names the path and the line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/checks/test_check.py:test_check_gives_the_line
  - tests/checks/test_check.py:test_check_gives_the_line_of_the_key
  - tests/checks/test_check.py:test_check_gives_the_line_of_a_missing_rule_and_line_1_for_the_keys
  - tests/checks/test_check.py:test_check_names_the_key_that_is_not_in_its_place
  - tests/checks/test_check.py:test_check_names_an_unknown_key_on_its_line
  - tests/checks/test_check.py:test_check_gives_the_line_of_a_spec_that_replaces_itself
  - tests/checks/test_check.py:test_a_reference_to_a_rule_without_a_valid_status_names_its_line
  - tests/checks/test_check.py:test_check_finds_front_matter_that_is_no_yaml
  - tests/checks/test_check.py:test_check_finds_a_lock_that_does_not_agree
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/checks/index.py
  - src/spezi/specs/project.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error line names the path and the line

An error line of `spezi check` must start with `<path>:<line>: `. The line is the line of the front matter key, of the entry or of the reference that the error names. Without such a line, it is 1.

Reason: An editor and a person go to the line of the error.

Test: `tests/checks/test_check.py`.
