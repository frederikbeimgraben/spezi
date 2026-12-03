---
id: "000228"
title: spezi list stops for an unknown kind
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/commands/test_queries.py:test_list_filters_by_kind
implementation:
  - src/spezi/commands/queries.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi list stops for an unknown kind

`spezi list <kind>` must stop with an error for an unknown kind. The error names each kind with its letter, for example `functional (F)`.

Reason: An empty list looks like a kind without rules.

Test: `tests/commands/test_queries.py`.
