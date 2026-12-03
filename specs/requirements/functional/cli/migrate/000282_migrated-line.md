---
id: "000282"
title: Each migration that changed a file gives one line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/migrations/test_migrations.py:test_update_moves_the_old_layout
  - tests/setup/migrations/test_migrations.py:test_update_of_the_kit_runs_no_migration_that_the_kit_holds
  - tests/setup/migrations/test_migrations.py:test_update_changes_the_old_paths_in_the_specs
  - tests/ui/test_output.py:test_a_migration_without_a_change_in_the_end_gives_no_line
  - tests/setup/migrations/test_migrations.py:test_update_with_an_old_pinned_kit_prints_each_migration_once
implementation:
  - src/spezi/setup/migrations/
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/setup/install.py
  - src/spezi/changes.py
scope:
  - src/spezi/
---

# Each migration that changed a file gives one line

The command must print one line `migrated: <description>` for each migration (spec 000081) that ran and that changed a file. A migration whose files have their content from the start of the command again at its end gives no line (spec 000077).

Reason: The person sees why files changed.

Test: `tests/setup/migrations/test_migrations.py`.
