---
id: "000081"
title: spezi migrates a project and its copies to a new kit
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/migrations/test_migrations.py:test_update_moves_the_old_layout
  - tests/setup/migrations/test_m0007_spec_references.py:test_the_migration_writes_the_code
  - tests/setup/migrations/test_m0007_spec_references.py:test_the_migration_writes_the_markdown
  - tests/setup/migrations/test_m0007_spec_references.py:test_the_migration_changes_nothing_twice
  - tests/setup/migrations/test_migrations.py:test_a_read_only_folder_moves_and_stays_writable
  - tests/setup/migrations/test_migrations.py:test_migration_5_renames_the_flake_input
implementation:
  - src/spezi/setup/migrations/
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/setup/install.py
scope:
  - src/spezi/
---

# spezi migrates a project and its copies to a new kit

A change of the kit that changes a file place, a file format or `spezi.toml` must come with a migration. A migration is a Python function in `src/spezi/setup/migrations/` that names the commit of the kit with the change.

Reason: A new kit can change the format without manual work in each project.

Test: `tests/setup/migrations/test_migrations.py`.
