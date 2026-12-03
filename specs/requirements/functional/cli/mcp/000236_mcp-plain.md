---
id: "000236"
title: The MCP server returns plain text
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_output.py:test_mcp_tools_give_the_plain_results
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# The MCP server returns plain text

The MCP server must return the plain text of each command (spec 000238).

Reason: An agent reads plain text, and a color code is noise for it.

Test: `tests/ui/test_output.py`.
