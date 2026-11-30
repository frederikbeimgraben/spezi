---
id: "000375"
title: A program older than the kit of the project stops the command
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
replaces:
  - "000293"
tests:
  - tests/migrations/test_migrations.py:test_an_older_program_stops_the_command
  - tests/test_program.py:test_an_older_program_stops_the_update
implementation:
  - src/spezi/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A program older than the kit of the project stops the command

When the own commit (spec 000371) is an ancestor of the kit commit in `spezi.lock` and not the
same commit, `spezi init`, `spezi update`, `spezi add` and `spezi install` must stop with this
error:

`this program is the kit at <own commit>, older than the kit at <commit> in spezi.lock; load a newer program`

They then change no file.

Reason: The kit of a project never goes back to an older commit.

Test: `tests/test_program.py`.
