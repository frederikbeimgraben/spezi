---
id: "000278"
title: A migration changes only the old format
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/migrations/test_migrations.py:test_a_migration_changes_nothing_twice
  - tests/setup/migrations/test_m0007_spec_references.py:test_the_migration_keeps_a_number_of_no_rule
  - tests/setup/migrations/test_migrations.py:test_migration_5_keeps_a_changed_ci_file
implementation:
  - src/spezi/setup/migrations/
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/setup/install.py
scope:
  - src/spezi/
---

# A migration changes only the old format

A migration (spec 000081) must change only what it finds in the old format.

Reason: A second run then changes nothing.

Test: `tests/setup/migrations/test_migrations.py`.
