---
id: "000356"
title: spezi check tells to run spezi install for a replaced rule in a skill
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/checks/test_check.py:test_check_tells_to_run_install_for_a_replaced_rule_in_a_skill
implementation:
  - src/spezi/checks/check.py
scope:
  - src/spezi/
---

# spezi check tells to run spezi install for a replaced rule in a skill

When a reference in a file `.claude/skills/spezi-*/*.md` names a rule that a project spec replaces, `spezi check` gives an error. The error line must end with `; run spezi install` and the rule (spec 000404). For example:

```text
.claude/skills/spezi-check/SKILL.md:45: github.com/frederikbeimgraben/spezi:000002 names a rule that a project spec replaces; run spezi install (000049)
```

Reason: `spezi install` changes the reference in the skill (spec 000355). A change by hand goes away at the next `spezi update`.

Test: `tests/checks/test_check.py`.
