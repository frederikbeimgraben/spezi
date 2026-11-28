---
id: "000282"
title: Each migration that ran gives one line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/migrations/test_migrations.py:test_update_moves_the_old_layout
  - tests/migrations/test_migrations.py:test_update_of_the_kit_runs_no_migration_that_the_kit_holds
  - tests/migrations/test_migrations.py:test_update_changes_the_old_paths_in_the_specs
implementation:
  - src/spezi/migrations/
  - src/spezi/kit.py
  - src/spezi/cli.py
  - src/spezi/install.py
scope:
  - src/spezi/
---

# Each migration that ran gives one line

The command must print one line `migrated: <description>` for each migration (spec 000081) that
ran.

Reason: The person sees why files changed.

Test: `tests/migrations/test_migrations.py`.
