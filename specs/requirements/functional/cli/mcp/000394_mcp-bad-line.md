---
id: "000394"
title: The MCP server answers a line that is not a message
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/servers/test_mcp.py:test_a_line_that_is_not_a_message_gets_an_error
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# The MCP server answers a line that is not a message

The MCP server (spec 000074) must answer each line of stdin that is not a JSON-RPC message with an error with the ID `null`:

| Line | Code | Message |
| --- | --- | --- |
| Not JSON | `-32700` | `Parse error` |
| JSON, but not a JSON-RPC message | `-32600` | `Invalid Request` |

Then the server reads the next line.

Reason: JSON-RPC 2.0 gives these errors. Without an answer, the client waits for ever.

Test: `tests/servers/test_mcp.py`.
