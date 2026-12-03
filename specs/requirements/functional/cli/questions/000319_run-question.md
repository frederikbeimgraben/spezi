---
id: "000319"
title: spezi init asks Run? before the copy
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

# spezi init asks Run? before the copy

Before the copy, `spezi init` must show a summary (spec 000320) and ask `Run?`, with the proposal yes. When the user answers no, or cancels, the command stops with an error before it changes a file. `spezi update` and `spezi add` ask `Run?` one time (spec 000350).

Reason: The person sees the change before it happens.

Test: `tests/ui/test_questions.py`.
