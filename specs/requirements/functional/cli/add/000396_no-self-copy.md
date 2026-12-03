---
id: "000396"
title: A project does not copy itself
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_kit.py:test_add_stops_for_the_project_itself
  - tests/setup/test_kit.py:test_a_table_for_the_project_itself_stops_each_command
  - tests/commands/test_configure.py:test_the_menu_does_not_add_the_project_itself
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/commands/configure.py
  - src/spezi/specs/project.py
scope:
  - src/spezi/
---

# A project does not copy itself

When the repository is `repo` of `spezi.toml`, these rules must apply:

| Where | Effect |
| --- | --- |
| `spezi add <repo>` (spec 000068) | It stops with an error before it changes a file. |
| `add a repository` in the menu of `spezi configure` (spec 000086) | The menu shows the error and does not add the repository. |
| A table `[upstream."<repo>"]` in `spezi.toml` | Each command stops with an error, as for the other errors of `spezi.toml`. |

The error is `<repo> is this project (repo in spezi.toml); a project cannot add itself`.

Reason: A copy of the project in itself has no use and gives each rule two times. The same rule stops this cycle for `transitive` (spec 000176).

Test: `tests/setup/test_kit.py`, `tests/commands/test_configure.py`.
