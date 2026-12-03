---
id: "000360"
title: spezi init keeps the files that exist
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_kit.py:test_init_keeps_the_files_that_exist
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi init keeps the files that exist

`spezi init` (spec 000066) must not change or delete a template, a skill file, the CI file or the entry `spezi` in `.mcp.json` that exists before the command. It writes only the files that are not there, as `spezi install` does (spec 000083). For each file that it keeps, it must show the line `hint: <path> exists; spezi init keeps it`.

Reason: A project can hold files with these names before the kit comes. The text of a person must not get lost.

Test: `tests/setup/test_kit.py`.
