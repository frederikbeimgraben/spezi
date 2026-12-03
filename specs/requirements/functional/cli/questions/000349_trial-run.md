---
id: "000349"
title: spezi update and spezi add run first in a temporary copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/ui/test_questions.py:test_update_shows_the_summary_and_asks_run_one_time
  - tests/test_rollback.py:test_apply_gives_the_owner_the_write_permission
implementation:
  - src/spezi/setup/trial.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi update and spezi add run first in a temporary copy

`spezi update` and `spezi add` must first run in a temporary copy of the project. The copy holds each file of the project that git does not ignore. It also holds the folders `.zed/spezi/` and `.vscode/spezi/` (spec 000089).

The trial run does all steps of the command: the copies, the transitive upstreams, the kit files, the index and `AGENTS.md`. A file that is the same in the project and in the copy after the trial run is not a change.

After the answer yes to `Run?` (spec 000350), the command must write the changes of the trial run into the project, and no other change. A file of the project or a folder above it can be without the write permission of the owner. Then the command must give it this permission before it writes or deletes the file.

Reason: The summary shows each change before it happens, also the changes of migrations and of the kit files. Old versions of the kit wrote some folders and files without the write permission.

Test: `tests/ui/test_questions.py`, `tests/test_rollback.py`.
