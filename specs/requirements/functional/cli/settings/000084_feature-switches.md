---
id: "000084"
title: spezi.toml switches the optional parts of the kit on and off
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/test_features.py:test_a_switch_off_removes_the_part
  - tests/test_features.py:test_ci_off_removes_the_empty_folders
  - tests/test_features.py:test_a_switch_on_writes_the_part_again
  - tests/test_features.py:test_mcp_off_keeps_the_other_servers
  - tests/setup/migrations/test_migrations.py:test_migration_8_removes_the_flake_switches
implementation:
  - src/spezi/specs/project.py
  - src/spezi/setup/install.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/migrations/m0008_no_flake.py
  - src/spezi/checks/check.py
  - src/spezi/data/spezi.toml
scope:
  - src/spezi/
  - spezi.toml
---

# spezi.toml switches the optional parts of the kit on and off

The table `[features]` of `spezi.toml` must hold one switch, `true` or `false`, for each optional part of the kit. A switch that is not in the table is `true`. The switches `flake` and `envrc` of an older kit are no error, and a migration removes them (spec 000369).

| Switch | Part of the kit | Removal when the switch is `false` |
| --- | --- | --- |
| `mcp` | The entry `spezi` in `.mcp.json` (spec 000066). | Remove the entry. Remove `.mcp.json` when nothing stays. |
| `agents` | The block in `AGENTS.md` (spec 000079). | Remove the block. Remove `AGENTS.md` when nothing stays. |
| `claude` | `CLAUDE.md` with the line `@AGENTS.md` (spec 000079). | Remove the file when it holds only this line, else show the line to remove. |
| `ci` | The CI job (spec 000066) and the entry in `.gitlab-ci.yml`. | Remove the CI file and the entry. Then remove each folder above the CI file that is empty, up to the root of the project. |
| `skills` | The skills `.claude/skills/spezi-*`. | Remove the folders. |

Reason: A project takes only the parts of the kit that it uses, and one place tells which parts these are.

Test: `tests/test_features.py`.
