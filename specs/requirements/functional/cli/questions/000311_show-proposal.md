---
id: "000311"
title: Each question shows its proposal
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_each_question_shows_its_proposal
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# Each question shows its proposal

Each question (spec 000085) must show its proposal.

Reason: The person accepts the proposal with one key.

Test: `tests/ui/test_questions.py`.
