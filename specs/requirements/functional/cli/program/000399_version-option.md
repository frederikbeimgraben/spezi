---
id: "000399"
title: spezi --version shows the version of the program
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_version.py:test_the_command_gives_its_version
  - tests/test_version.py:test_the_version_is_0_0_0_without_metadata
implementation:
  - src/spezi/cli.py
  - src/spezi/version.py
scope:
  - src/spezi/
---

# spezi --version shows the version of the program

`spezi --version` must print the line `spezi <version>` to stdout and end with the exit code 0.
`<version>` is the version of the package `spezi-kit` (spec 000207, 000208). Without the
metadata of the package, `<version>` is `0.0.0`.

Reason: A person and a script see which version of the program runs.

Test: `tests/test_version.py`.
