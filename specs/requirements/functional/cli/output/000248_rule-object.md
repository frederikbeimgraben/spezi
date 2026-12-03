---
id: "000248"
title: A rule object has five keys
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/ui/test_json.py:test_list_and_resolve_give_rules
implementation:
  - src/spezi/ui/data.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A rule object has five keys

A rule object of the JSON output (spec 000080) must hold `kind` (the kind letter), `id` (the short form (spec 000047)), `status`, `title` and `path`.

Reason: A script finds each part of a rule without parsing.

Test: `tests/ui/test_json.py`.
