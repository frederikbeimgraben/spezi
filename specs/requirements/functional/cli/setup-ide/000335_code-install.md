---
id: "000335"
title: spezi setup-ide code offers to install the extension
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_setup_ide.py:test_code_gets_the_vsix
  - tests/setup/test_setup_ide.py:test_code_without_the_program_code_does_not_ask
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

# spezi setup-ide code offers to install the extension

For `code`, `spezi setup-ide` must ask, with the questions (spec 000085), whether to run `code --install-extension .vscode/spezi/spezi.vsix`. With `-y`, without a terminal or without the program `code` on `PATH`, it does not ask and only shows this command.

Reason: The person installs the extension with one answer.

Test: `tests/setup/test_setup_ide.py`.
