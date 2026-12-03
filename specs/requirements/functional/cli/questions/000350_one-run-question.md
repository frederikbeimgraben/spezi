---
id: "000350"
title: spezi update and spezi add ask Run? one time
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_update_cancel_changes_no_file
  - tests/ui/test_questions.py:test_cancel_at_a_changed_template_changes_no_file
implementation:
  - src/spezi/cli.py
  - src/spezi/setup/kit.py
scope:
  - src/spezi/
---

# spezi update and spezi add ask Run? one time

After the trial run (spec 000349), `spezi update` and `spezi add` must show one summary (spec 000320) for all repositories and ask `Run?` one time, with the proposal yes.

When the user answers no, or cancels, the command stops with an error. It then changes no file of the project.

Reason: The person sees all changes together and decides one time.

Test: `tests/ui/test_questions.py`.
