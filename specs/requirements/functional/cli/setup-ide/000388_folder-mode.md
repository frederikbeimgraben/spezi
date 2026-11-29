---
id: "000388"
title: The folder of an editor extension has the mode of a new folder
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_setup_ide.py:test_the_folder_has_the_mode_of_a_new_folder
implementation:
  - src/spezi/ide.py
scope:
  - src/spezi
---

# The folder of an editor extension has the mode of a new folder

`spezi setup-ide` (spec 000089) must give the folders `.zed/spezi` and `.vscode/spezi` the mode
that a new folder gets from the umask.

Reason: The folder came from a temporary folder with the mode 0700. Then a different user of the
computer or of a container cannot read it.

Test: `tests/test_setup_ide.py`.
