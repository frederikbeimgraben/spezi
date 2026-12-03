---
id: "000351"
title: spezi update without a change does not ask Run?
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_update_without_a_change_does_not_ask
  - tests/setup/test_transitive.py:test_update_without_a_new_commit_changes_no_file
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi update without a change does not ask Run?

When the trial run of `spezi update` (spec 000349) changes no file, the command must give the line `nothing to update`. It must not ask `Run?`. It must stop with the exit code 0.

Reason: A question without an effect only costs time.

Test: `tests/ui/test_questions.py`.
