---
id: "000358"
title: A write error after Run? restores the project
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_rollback.py:test_a_write_error_restores_each_file
  - tests/test_rollback.py:test_a_file_that_cannot_be_written_keeps_the_error
implementation:
  - src/spezi/setup/trial.py
scope:
  - src/spezi/
---

# A write error after Run? restores the project

`spezi update` or `spezi add` can fail to write a change of the trial run (spec 000349) into the project. Then the command must give each file that it changed its old content again. After that, it must stop with one line `spezi: <path>: <cause>; no file changed`.

Reason: The project is then either old or new, and never half of each.

Test: `tests/test_rollback.py`.
