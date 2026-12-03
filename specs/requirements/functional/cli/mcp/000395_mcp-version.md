---
id: "000395"
title: The MCP server gives the version of the program
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/servers/test_mcp.py:test_the_server_gives_the_version_of_the_package
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# The MCP server gives the version of the program

The MCP server (spec 000074) must give the version of the package in `serverInfo.version` of its answer to `initialize`. The version is the same as in `spezi --version` (spec 000207).

Reason: A client shows which version of spezi it uses.

Test: `tests/servers/test_mcp.py`.
