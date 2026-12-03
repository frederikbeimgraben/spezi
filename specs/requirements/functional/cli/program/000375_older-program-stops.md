---
id: "000375"
title: A program older than the kit of the project stops the command
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
replaces:
  - "000293"
tests:
  - tests/setup/migrations/test_migrations.py:test_an_older_program_stops_the_command
  - tests/test_program.py:test_an_older_program_stops_the_update
  - tests/test_program.py:test_an_older_program_stops_init_without_spezi_lock_in_the_error
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A program older than the kit of the project stops the command

When the own commit (spec 000371) is an ancestor of the kit commit in `spezi.lock` and not the same commit, `spezi init`, `spezi update`, `spezi add` and `spezi install` must stop with this error:

`this program is the kit at <own commit>, older than the kit at <commit> in spezi.lock; load a newer program`

For `spezi init`, the kit commit is the commit of the kit that `spezi init` loads. Then the error has no ` in spezi.lock`, because the project has no `spezi.lock` yet.

They then change no file.

Reason: The kit of a project never goes back to an older commit.

Test: `tests/test_program.py`.
