---
id: "000331"
title: server.json holds the program and the suffixes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_setup_ide.py:test_zed_gets_the_source_of_the_extension
implementation:
  - src/spezi/setup/ide.py
  - src/spezi/cli.py
  - src/spezi/setup/kit.py
  - src/spezi/data/editors/
  - flake.nix
scope:
  - src/spezi/
  - flake.nix
---

# server.json holds the program and the suffixes

`server.json` (spec 000089) must hold `command`, the words of the command that starts the program (spec 000377) with `lsp` at the end, and `suffixes`, the suffixes of `code_suffixes` (spec 000078).

Reason: The extension finds the program and the files to serve without a setting of its own.

Test: `tests/setup/test_setup_ide.py`.
