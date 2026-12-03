---
id: "000159"
title: A copy leaves out the own folders of its repository
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_kit.py:test_init_leaves_out_the_own_folders_of_the_kit
  - tests/ui/test_questions.py:test_add_shows_no_rule_of_an_own_folder
  - tests/ui/test_questions.py:test_update_shows_no_rule_of_an_own_folder
implementation:
  - src/spezi/changes.py
  - src/spezi/checks/check.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/install.py
scope:
  - specs/
---

# A copy leaves out the own folders of its repository

When the `spezi.toml` of the repository has `own`, the copy (spec 000048) must not hold the folders below `specs/` that `own` names. An example is `own = ["requirements/"]`.

Reason: These folders hold the rules that apply only to the repository itself.

Test: `tests/setup/test_kit.py`.
