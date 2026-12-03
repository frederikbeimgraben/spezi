---
id: "000366"
title: An error of the system stops with one line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_output.py:test_an_error_of_the_system_gives_one_line
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# An error of the system stops with one line

A command can stop because the system cannot read or write a file or start a program. An example is a read-only file or a full disk. Then the command must print `spezi: <path>: <cause>` to stderr, on a terminal without `--raw` as an error block (spec 000382), or with `--json` the object `{"error": "<path>: <cause>"}` to stdout (spec 000251). Without a path, the line holds only `<cause>`. The command must end with the exit code 1. It must not print a traceback.

Reason: A person sees which file has the problem, and a script reads the error from stdout.

Test: `tests/ui/test_output.py`.
