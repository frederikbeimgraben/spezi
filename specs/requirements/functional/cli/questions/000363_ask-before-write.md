---
id: "000363"
title: init and setup-ide ask each question before they change a file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_questions.py:test_init_asks_for_the_line_before_run
  - tests/setup/test_setup_ide.py:test_code_asks_before_it_writes
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/setup/ide.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# init and setup-ide ask each question before they change a file

`spezi init` must ask whether to add the line to `CLAUDE.md` (spec 000316) before `Run?` (spec 000319). The summary (spec 000320) must show each line to add.

`spezi setup-ide code` must ask whether to run `code --install-extension` before it writes `.vscode/spezi/` (spec 000089).

Reason: A person who cancels a question finds the project as before, as the message `no file changed` says.

Test: `tests/ui/test_questions.py`, `tests/setup/test_setup_ide.py`.
