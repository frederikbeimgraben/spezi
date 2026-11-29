---
id: "000359"
title: The MCP server runs one writing tool at a time
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
implementation: null
scope:
  - src/spezi/
---

# The MCP server runs one writing tool at a time

The MCP server (spec 000074) must run the tools `install`, `configure`, `remove` and `new` one
after the other. A call that comes while another of these tools runs must wait until it ends.

Reason: An agent can send several calls at the same time. Two writes at the same time can lose
a change or break `spezi.toml`, `spezi.lock` or a copy.

Test: `tests/test_mcp.py`.
