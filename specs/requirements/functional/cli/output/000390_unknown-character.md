---
id: "000390"
title: A character that the output cannot encode becomes ?
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_output.py:test_a_character_that_stdout_cannot_encode_becomes_a_question_mark
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi
---

# A character that the output cannot encode becomes ?

When the character set of stdout or stderr does not have a character, the program must write
`?` in place of the character. It must not stop with an error.

Reason: Without this rule, a terminal that is not UTF-8 stops the command at a character. Such a
character is an arrow or a frame of the spinner (spec 000380).

Test: `tests/test_output.py`.
