---
id: "000293"
title: An older program stops the command
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-11-29
replaced_by:
  - "000375"
scope:
  - src/spezi/
---

# An older program stops the command

`spezi install`, `spezi update` and `spezi add` must stop with an error when this program is an older commit of the kit than the kit commit in `spezi.lock`.

Reason: An older program does not know the migrations and the rules of the newer kit.

Test: `tests/setup/migrations/test_migrations.py`.
