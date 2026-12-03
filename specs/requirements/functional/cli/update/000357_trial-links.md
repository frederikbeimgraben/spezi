---
id: "000357"
title: The trial copy holds the content behind a link
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_trial.py:test_the_trial_run_changes_no_file_behind_a_link
  - tests/setup/test_trial.py:test_yes_writes_through_the_link
implementation:
  - src/spezi/setup/trial.py
  - src/spezi/changes.py
scope:
  - src/spezi/
---

# The trial copy holds the content behind a link

For a symbolic link in the project, the temporary copy of `spezi update` and `spezi add` (spec 000349) must hold the files behind the link, and not the link. Only after the answer yes to `Run?` (spec 000350), the command writes the changes through the link.

Reason: The trial run must not change a file of the project, also not a file behind a link.

Test: `tests/setup/test_trial.py`.
