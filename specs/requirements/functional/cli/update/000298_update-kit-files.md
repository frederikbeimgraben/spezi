---
id: "000298"
title: spezi update of the kit replaces the kit files
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_install.py:test_update_keeps_the_other_keys_of_the_mcp_entry
  - tests/ui/test_questions.py:test_update_keeps_a_changed_template
  - tests/setup/test_install.py:test_update_sets_the_commit_of_a_nix_run_entry
  - tests/setup/test_install.py:test_update_keeps_a_different_mcp_entry
  - tests/setup/test_kit.py:test_update_of_the_kit_without_a_new_commit_changes_no_skill
  - tests/ui/test_questions.py:test_update_takes_a_skill_of_the_old_kit_as_unchanged
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/setup/devshell.py
scope:
  - src/spezi/
---

# spezi update of the kit replaces the kit files

For the kit, `spezi update` must also replace the templates, the skills and the CI files (spec 000066). A template, a skill or a CI file that the user keeps (spec 000318) stays.

When the entry `spezi` in `.mcp.json` is `nix run github:frederikbeimgraben/spezi/<commit>` (spec 000377), `spezi update` must set `<commit>` to the new kit commit. It changes only `command` and `args`, and the other keys of the entry, for example `env`, stay. Without the entry, it must write the command that starts the program (spec 000377). A different entry stays.

Reason: The project gets the new templates and skills with the new rules.

Test: `tests/ui/test_questions.py`.
