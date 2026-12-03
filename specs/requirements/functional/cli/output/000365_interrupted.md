---
id: "000365"
title: Ctrl+C outside a question stops with the line interrupted
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_output.py:test_ctrl_c_outside_a_question_gives_interrupted
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# Ctrl+C outside a question stops with the line interrupted

Ctrl+C while a command runs and asks no question must stop the command with the exit code 130.
The command must print `spezi: interrupted` to stderr, on a terminal without `--raw` as an error block (spec 000382), or with `--json` the object `{"error": "interrupted"}` to stdout (spec 000080). It must not print a traceback.

Reason: A person and a script see that the command stopped, and the code 130 is the usual code of Ctrl+C.

Test: `tests/ui/test_output.py`.
