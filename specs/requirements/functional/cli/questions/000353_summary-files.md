---
id: "000353"
title: The summary lists the changed files outside the copies
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_questions.py:test_update_shows_the_summary_and_asks_run_one_time
implementation:
  - src/spezi/setup/review.py
  - src/spezi/setup/trial.py
scope:
  - src/spezi/
---

# The summary lists the changed files outside the copies

The summary of `spezi update` and `spezi add` must list the changed files below the parts of the repositories (spec 000352). These are the files that the trial run (spec 000349) adds, changes or removes. A file below `specs/.upstream/` is not in the list.

Each file has one line `<A|M|D> <path>`, sorted by path. `<path>` starts at the root of the project.

Reason: The kit files and `spezi.lock` can change also without a rule change.

Test: `tests/ui/test_questions.py`.
