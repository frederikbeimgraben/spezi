---
id: "000362"
title: An error of spezi init after Run? restores the project
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_rollback.py:test_a_failed_init_restores_the_project
  - tests/test_rollback.py:test_undoing_restores_files_and_folders
implementation:
  - src/spezi/changes.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error of spezi init after Run? restores the project

`spezi init` can stop with an error after the answer to `Run?` (spec 000319). Then the command must give each file that it changed its old content again. It must also delete each file and each folder that it created. After that, it must stop with one line `spezi: <cause>; no file changed`. On a terminal without `--raw`, this line is an error block (spec 000382).

Reason: The project is then as before, and the person can run `spezi init` again.

Test: `tests/test_rollback.py`.
