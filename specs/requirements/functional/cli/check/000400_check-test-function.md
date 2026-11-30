---
id: "000400"
title: spezi check finds each test function
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/test_check.py:test_check_finds_a_missing_test_function
implementation:
  - src/spezi/check.py
scope:
  - src/spezi/
---

# spezi check finds each test function

For each entry `<path>:<function>` of `tests` (spec 000009), `spezi check` must find the function
in the file:

| File | The function is there when |
| --- | --- |
| A file with the end `.py` | A line starts with `def <name>(` or `async def <name>(`, after spaces or no spaces. |
| Each other file | The file has `<name>` as a full word. |

`<name>` is the part of `<function>` after the last `.`, or all of `<function>` without a `.`.

For a function that is not there, the command must give the error
`tests entry '<entry>' names no test function (000400)`.

Reason: An entry that names no test does not show that a test checks the rule.

Test: `tests/test_check.py`.
