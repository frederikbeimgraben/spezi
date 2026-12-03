---
id: "000391"
title: The menu asks no checklist without choices
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/commands/test_configure.py:test_the_menu_asks_no_checklist_without_choices
implementation:
  - src/spezi/commands/configure.py
scope:
  - src/spezi/
---

# The menu asks no checklist without choices

When a checklist of the menu of `spezi configure` (spec 000086) has no choices, the menu must not ask it. This applies to `code_dirs`, `code_suffixes` and the `include` of a repository.

The menu must show `<question>: nothing to choose; the value stays` and keep the value. Then the menu shows the list of settings again.

Reason: A checklist without choices stops the program with an error. A project without a folder of code has no choices for `code_dirs`.

Test: `tests/commands/test_configure.py`.
