---
id: "000312"
title: A value of the command line replaces its question
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_a_value_of_the_command_line_replaces_its_question
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A value of the command line replaces its question

A value that the command line gives must replace its question (spec 000085).

Reason: A person who gives a value does not get the same question.

Test: `tests/ui/test_questions.py`.
