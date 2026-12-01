---
id: "000364"
title: An error of spezi remove or spezi configure restores the project
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_rollback.py:test_a_failed_remove_restores_the_project
  - tests/test_rollback.py:test_a_failed_index_after_remove_restores_the_project
  - tests/test_rollback.py:test_a_failed_configure_restores_the_project
implementation:
  - src/spezi/changes.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error of spezi remove or spezi configure restores the project

`spezi remove` (spec 000087) and `spezi configure` (spec 000086) run the steps of `spezi install` after their change. When one of them stops with an error, the command must give each file that it changed its old content again. It must also delete each file and each folder that it created. After that, it must stop with one line `spezi: <cause>; no file changed`.
On a terminal without `--raw`, this line is an error block (spec 000382).

Reason: The project is then as before, and never without a table but with an old index.

Test: `tests/test_rollback.py`.
