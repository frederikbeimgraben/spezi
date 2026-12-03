---
id: "000388"
title: The folder of an editor extension has the mode of a new folder
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_setup_ide.py:test_the_folder_has_the_mode_of_a_new_folder
  - tests/setup/test_setup_ide.py:test_a_read_only_source_gives_files_that_can_change
implementation:
  - src/spezi/setup/ide.py
scope:
  - src/spezi
---

# The folder of an editor extension has the mode of a new folder

`spezi setup-ide` (spec 000089) must give the folders `.zed/spezi` and `.vscode/spezi` the mode that a new folder gets from the umask.

Reason: A temporary folder has the mode 0700. With this mode, a different user of the computer or of a container cannot read the folder.

Test: `tests/setup/test_setup_ide.py`.
