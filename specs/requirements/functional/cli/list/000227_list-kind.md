---
id: "000227"
title: spezi list with a kind prints only this kind
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/commands/test_queries.py:test_list_filters_by_kind
  - tests/commands/test_queries.py:test_list_takes_the_kind_in_each_case
implementation:
  - src/spezi/commands/queries.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi list with a kind prints only this kind

`spezi list <kind>` must print only the rules of this kind. `<kind>` is a kind or its letter (spec 000004), in upper or lower case.

Reason: An agent finds the rules of one kind without a filter of its own.

Test: `tests/commands/test_queries.py`.
