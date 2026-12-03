---
id: "000234"
title: The MCP tool configure takes a key and a value
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/servers/test_mcp.py:test_the_tool_configure_takes_a_key_and_a_value
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# The MCP tool configure takes a key and a value

The MCP tool `configure` must take a key and a value, as `spezi configure <key> <value>` does (spec 000267).

Reason: An MCP tool cannot show a menu.

Test: `tests/servers/test_mcp.py`.
