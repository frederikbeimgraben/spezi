---
id: "000086"
title: spezi configure changes the settings in spezi.toml
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/commands/test_configure.py:test_the_menu_saves_the_changes
  - tests/commands/test_configure.py:test_the_menu_discards_the_changes
  - tests/commands/test_configure.py:test_configure_asks_the_forge_for_ci
  - tests/commands/test_configure.py:test_configure_none_turns_ci_off
  - tests/commands/test_configure.py:test_the_menu_shows_the_values_of_settings_that_do_not_fit
  - tests/commands/test_configure.py:test_the_menu_changes_ste_and_own
  - tests/commands/test_configure.py:test_the_menu_offers_the_default_file_types
  - tests/commands/test_configure.py:test_the_menu_keeps_the_cursor_on_the_changed_key
implementation:
  - src/spezi/commands/configure.py
  - src/spezi/setup/settings.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi configure changes the settings in spezi.toml

`spezi configure` must show a menu on a terminal. The menu must show each key of the table below with its value. It must also show one line for each repository of `[upstream]` with its `ref` and its `include`, and the items `add a repository`, `save` and `discard`. At the start, the cursor is on `save`. After a change, the cursor is on the line of the changed key or repository.

| Item | Question |
| --- | --- |
| `forge` | One of `github`, `gitlab`, `codeberg` and `none`. `none` removes `forge` and sets `features.ci` to `false`. |
| `base_ref`, `max_elements` | A text, with a check of its type (spec 000078) |
| `code_dirs`, `code_suffixes` | The checklists (spec 000085), with the values of `spezi.toml` checked. The checklist of `code_suffixes` also has the default file types. |
| `own` | A checklist of the folders directly below `specs/` that are not hidden and of the values of `spezi.toml`, with the values of `spezi.toml` checked |
| `ste` | None. The item changes the value from `true` to `false` or back. |
| `features.<switch>` | None. The item changes the switch from `true` to `false` or back. To set `features.ci` to `true` without `forge`, the item first asks for the forge, with the forge of `git remote origin` as proposal. |
| A repository | `ref` with the choices of `spezi add`, the folders with the checklist of `spezi add`, or `remove`. The kit has no `remove`. |
| `add a repository` | The questions of `spezi add` for `<repo>`, `<ref>` and the folders |

Reason: A person changes a setting without the TOML syntax.

Test: `tests/commands/test_configure.py`.
