---
id: "000364"
title: An error of spezi remove restores the project
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_rollback.py:test_a_failed_remove_restores_the_project
  - tests/test_rollback.py:test_a_failed_index_after_remove_restores_the_project
implementation:
  - src/spezi/changes.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error of spezi remove restores the project

`spezi remove` (spec 000087) runs the steps of `spezi install` after the removal. When it stops
with an error, the command must give each file that it changed its old content again. It must also delete
each file and each folder that it created. After that, it must stop with one line
`spezi: <cause>; no file changed`.

Reason: The project is then as before, and never without a table but with an old index.

Test: `tests/test_rollback.py`.
