---
id: "000361"
title: The folder checklist shows the own folders unticked
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_questions.py:test_add_shows_the_own_folders_unticked
  - tests/setup/test_kit.py:test_the_folder_checklist_unticks_the_own_folders
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/commands/configure.py
scope:
  - src/spezi/
---

# The folder checklist shows the own folders unticked

This rule applies to the checklist of the folders to copy in `spezi add` (spec 000317) and in `spezi configure` (spec 000086). The checklist must show each folder of `own` of the repository (spec 000159) and each folder below it. Such a folder must be unticked when the checklist opens, unless `include` names it.

When the person ticks all folders that are not in `own` and no folder of `own`, the command must write no `include`. When the person ticks a folder of `own`, `include` must name it, and the copy holds it.

Reason: The person sees all folders, and a copy holds the rules of `own` only when the person chooses them.

Test: `tests/ui/test_questions.py`, `tests/setup/test_kit.py`.
