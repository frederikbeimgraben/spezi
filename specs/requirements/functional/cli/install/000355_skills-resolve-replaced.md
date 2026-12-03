---
id: "000355"
title: A skill names the project rule in place of a rule that it replaces
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_install.py:test_install_names_the_replacing_spec_in_a_skill
  - tests/setup/test_install.py:test_install_keeps_the_other_text_of_a_skill
  - tests/setup/test_install.py:test_update_of_the_kit_keeps_the_replacing_spec_in_a_skill
  - tests/setup/migrations/test_m0007_spec_references.py:test_the_migration_keeps_a_skill_with_a_replacing_spec
implementation:
  - src/spezi/specs/refs.py
  - src/spezi/setup/install.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/migrations/m0007_spec_references.py
scope:
  - src/spezi/
---

# A skill names the project rule in place of a rule that it replaces

After `spezi init`, `spezi install`, `spezi update` and `spezi add`, no reference in a file `.claude/skills/spezi-*/*.md` must name a rule of a copy that a project spec replaces (spec 000049). A project spec replaces a rule when its status is `draft` or `approved` and its `replaces` names the rule.

The command must change each item of a reference that names such a rule to the numbers of the project specs that replace it. It must sort the items of the reference in ascending order and remove a number that is in the reference two times. For example, `(spec github.com/frederikbeimgraben/spezi:000002)` becomes `(spec 000001)`.

`spezi install` must also do this in a skill file that exists. It must change only these items.
The other text of the file must stay.

Reason: The project rule is the rule in force. A skill that names the replaced rule sends an agent to the wrong rule, and `spezi check` finds an error in it. The change by the command keeps the result after the next update.

Test: `tests/setup/test_install.py`.
