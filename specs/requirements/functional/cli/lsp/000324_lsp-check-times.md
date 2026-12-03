---
id: "000324"
title: The language server checks at three times
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/servers/test_lsp.py:test_the_server_checks_the_text_while_it_changes
  - tests/servers/test_lsp.py:test_a_check_of_the_project_does_not_hold_other_requests
implementation:
  - src/spezi/servers/lsp.py
  - src/spezi/checks/check.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# The language server checks at three times

The language server (spec 000088) must check the project at these times:

1. When the client starts it: the whole project, from the files on the disk.
2. 300 ms after the last change of an open file: only this file, with the text in the editor.
3. When the client saves a file: the whole project, from the files on the disk. The server removes each diagnostic of a file that has no error and no warning now.

A check of the whole project runs in the background. The server answers a hover or a definition while it runs.

Reason: A person sees an error while typing. A full check runs only when the files change on the disk.

Test: `tests/servers/test_lsp.py`.
