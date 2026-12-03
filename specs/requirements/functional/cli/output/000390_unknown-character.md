---
id: "000390"
title: A character that the output cannot encode becomes ?
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_output.py:test_a_character_that_stdout_cannot_encode_becomes_a_question_mark
  - tests/ui/test_questions.py:test_a_checklist_without_utf8_shows_ascii_marks
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi
---

# A character that the output cannot encode becomes ?

When the character set of stdout or stderr does not have a character, the program must write `?` in place of the character. It must not stop with an error.

A checklist (spec 000085) on such a stdout must show `[x]` for a checked item and `[ ]` for an item that is not checked.

Reason: Without this rule, a terminal that is not UTF-8 stops the command at a character. Such a character is an arrow or a frame of the spinner (spec 000380). With `?` for both marks, a person cannot see which items of a checklist have a mark.

Test: `tests/ui/test_output.py`.
