---
id: "000311"
title: Each question shows its proposal
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/test_questions.py:test_each_question_shows_its_proposal
implementation:
  - src/spezi/ask.py
  - src/spezi/kit.py
  - src/spezi/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# Each question shows its proposal

Each question (spec 000085) must show its proposal.

Reason: The person accepts the proposal with one key.

Test: `tests/test_questions.py`.
