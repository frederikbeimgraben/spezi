---
id: "000321"
title: spezi init writes no file before Run?
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_init_cancel_changes_no_file
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi init writes no file before Run?

`spezi init` must not change a file before the answer to `Run?` (spec 000319).

Reason: A person who cancels finds the project as before.

Test: `tests/ui/test_questions.py`.
