---
id: "000359"
title: The MCP server runs one writing tool at a time
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/servers/test_mcp.py:test_writing_tools_run_one_at_a_time
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# The MCP server runs one writing tool at a time

The MCP server (spec 000074) must run the tools `install`, `configure`, `remove` and `new` one after the other. A call that comes while another of these tools runs must wait until it ends.

Reason: An agent can send several calls at the same time. Two writes at the same time can lose a change or break `spezi.toml`, `spezi.lock` or a copy.

Test: `tests/servers/test_mcp.py`.
