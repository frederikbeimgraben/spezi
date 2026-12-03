---
id: "000400"
title: spezi check finds each test function
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/checks/test_check.py:test_check_finds_a_missing_test_function
implementation:
  - src/spezi/checks/check.py
scope:
  - src/spezi/
---

# spezi check finds each test function

For each entry `<path>:<function>` of `tests` (spec 000009), `spezi check` must find the function in the file:

| File | The function is there when |
| --- | --- |
| A file with the end `.py` | A line starts with `def <name>(` or `async def <name>(`, after spaces or no spaces. |
| Each other file | The file has `<name>` as a full word. |

`<name>` is the part of `<function>` after the last `.`, or all of `<function>` without a `.`.

For a function that is not there, the command must give the warning `<path>:<line>: warning: tests entry '<entry>' names no test function (000400)`. The line is the line of the entry. The warning does not change the exit code (spec 000344). The switch `ste` (spec 000339) does not turn the warning off.

Reason: An entry that names no test does not show that a test checks the rule. A commit can hold a spec before its tests (spec 000002), and that commit must pass the check.

Test: `tests/checks/test_check.py`.
