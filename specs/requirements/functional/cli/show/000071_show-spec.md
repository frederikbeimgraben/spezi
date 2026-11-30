---
id: "000071"
title: spezi show prints the full text of a spec
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/test_queries.py:test_show_prints_the_full_text
  - tests/test_queries.py:test_resolve_and_show_stop_for_a_long_form
implementation:
  - src/spezi/queries.py
scope:
  - src/spezi/
---

# spezi show prints the full text of a spec

`spezi show <id>` must print the full text of the spec file for the short form of its ID
(spec 000047). For a different form, the command must stop with the error `<id> names no rule`.

Reason: An agent reads a rule of a copy with the same command as a rule of the project.

Test: `tests/test_queries.py`.
