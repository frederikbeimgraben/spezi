---
id: "000086"
title: spezi configure changes the settings in spezi.toml
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_configure.py:test_the_menu_saves_the_changes
  - tests/test_configure.py:test_the_menu_discards_the_changes
  - tests/test_configure.py:test_configure_asks_the_forge_for_ci
  - tests/test_configure.py:test_configure_none_turns_ci_off
  - tests/test_configure.py:test_the_menu_shows_the_values_of_settings_that_do_not_fit
implementation:
  - src/spezi/configure.py
  - src/spezi/settings.py
  - src/spezi/cli.py
  - src/spezi/mcp_server.py
scope:
  - src/spezi/
---

# spezi configure changes the settings in spezi.toml

`spezi configure` must show a menu on a terminal. The menu must show each key of the table below
with its value. It must also show one line for each repository of `[upstream]` with its `ref`
and its `include`, and the items `add a repository`, `save` and `discard`.

| Item | Question |
| --- | --- |
| `forge` | One of `github`, `gitlab`, `codeberg` and `none`. `none` removes `forge` and sets `features.ci` to `false`. |
| `base_ref`, `max_elements` | A text, with a check of its type (spec 000078) |
| `code_dirs`, `code_suffixes` | The checklists (spec 000085), with the values of `spezi.toml` checked |
| `features.<switch>` | None. The item changes the switch from `true` to `false` or back. To set `features.ci` to `true` without `forge`, the item first asks for the forge, with the forge of `git remote origin` as proposal. |
| A repository | `ref` with the choices of `spezi add`, the folders with the checklist of `spezi add`, or `remove`. The kit has no `remove`. |
| `add a repository` | The questions of `spezi add` for `<repo>`, `<ref>` and the folders |

Reason: A person changes a setting without the TOML syntax.

Test: `tests/test_configure.py`.
