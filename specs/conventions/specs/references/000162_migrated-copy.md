---
id: "000162"
title: A copy of an older kit holds the migrated rules
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/migrations/test_migrations.py:test_migration_5_renames_the_kit_in_a_copy
implementation:
  - src/spezi/changes.py
  - src/spezi/checks/check.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/install.py
scope:
  - specs/
---

# A copy of an older kit holds the migrated rules

When the repository uses an older kit, the copy (spec 000048) must hold its rules after the migrations. Else the copy must hold the rules with no change.

Reason: The check of the project reads every rule in the current format.

Test: `tests/setup/migrations/test_migrations.py`.
