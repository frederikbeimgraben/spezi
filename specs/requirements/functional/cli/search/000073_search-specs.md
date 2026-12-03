---
id: "000073"
title: spezi search finds rules by a text
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/commands/test_queries.py:test_search_ignores_the_case
implementation:
  - src/spezi/commands/queries.py
scope:
  - src/spezi/
---

# spezi search finds rules by a text

`spezi search <text>` must print the lines of `spezi list` for each rule whose title or body holds `<text>`.

Reason: An agent finds the rules of a topic without a search by hand.

Test: `tests/commands/test_queries.py`.
