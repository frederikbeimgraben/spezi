---
id: "000403"
title: A message names a rule that the project can read
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/checks/test_check.py:test_a_message_in_a_project_names_the_rule_of_the_kit_copy
  - tests/checks/test_check.py:test_a_message_in_a_project_names_no_rule_that_the_copy_does_not_have
  - tests/checks/test_check.py:test_a_ste_warning_in_a_project_names_the_ste_convention
implementation:
  - src/spezi/specs/cite.py
  - src/spezi/checks/check.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A message names a rule that the project can read

An error or a warning of spezi can name a rule of the kit in parentheses, for example `(000009)`. spezi must write this rule in the form of this table:

| Project | Rule in the copy of the kit (spec 000048) | Form |
| --- | --- | --- |
| The kit itself (`repo` in `spezi.toml` is the kit) | Yes or no | The number, for example `(000009)`. |
| A different project | Yes | The short form of a different repository (spec 000047), for example `(github.com/frederikbeimgraben/spezi:000009)`. |
| A different project | No | No rule. The message has no parentheses. |

In a different project, a warning of the STE check (spec 000093) names a different rule of the kit: the rule for ASD-STE100 (spec 000025). It uses the form of the table.

`spezi show` with this form shows the rule in each project (spec 000071).

Reason: A person and an agent read the rule of a message in the project where the message shows.

Test: `tests/checks/test_check.py`.
