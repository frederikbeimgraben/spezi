---
id: "000122"
title: A new rule gets the highest number plus one
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/commands/test_new.py:test_new_writes_a_spec_that_passes_the_check
  - tests/commands/test_new.py:test_new_skips_the_numbers_of_the_copies
implementation:
  - src/spezi/checks/check.py
  - spezi.toml
scope:
  - specs/
---

# A new rule gets the highest number plus one

A new rule must get the highest number of the branch and of the base branch, plus one.
`base_ref` in `spezi.toml` names the base branch.

Reason: The command `spezi new` gives this number, so that nobody counts by hand.

Test: `tests/commands/test_new.py`.
