---
id: "000404"
title: A message names its rule at the end
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_json.py:test_each_message_names_its_rule_at_the_end
implementation:
  - src/spezi/checks/check.py
  - src/spezi/specs/project.py
scope:
  - src/spezi/
---

# A message names its rule at the end

An error or a warning of `spezi` that names a rule must name it at the end, in parentheses (spec 000403). An example is `file name has the wrong form (000016)`. The message must not name the rule in a different place.

Reason: A person finds the rule in each message at the same place. The key `rule` of the JSON output (spec 000249) then holds the rule of each message.

Test: `tests/ui/test_json.py`.
