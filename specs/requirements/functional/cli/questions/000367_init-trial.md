---
id: "000367"
title: spezi init runs first in a temporary copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_questions.py:test_init_shows_the_files_before_run
  - tests/ui/test_questions.py:test_init_keeps_a_file_that_git_ignores
implementation:
  - src/spezi/cli.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/trial.py
  - src/spezi/setup/devshell.py
scope:
  - src/spezi/
---

# spezi init runs first in a temporary copy

After its questions, `spezi init` must run in a temporary copy of the project, as `spezi update` and `spezi add` do (spec 000349). Before `Run?` (spec 000319), it must show its summary (spec 000368). After `Run?`, the changes of the copy go into the project (spec 000358).

In each trial run, a file of the project that the copy did not get must stay as it is. An example is a file that git ignores.

Reason: The person sees each file that init writes before it writes it, as with update and add.

Test: `tests/ui/test_questions.py`.
