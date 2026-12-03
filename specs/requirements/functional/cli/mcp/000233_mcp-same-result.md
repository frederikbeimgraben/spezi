---
id: "000233"
title: An MCP tool gives the result of its command
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_output.py:test_mcp_tools_give_the_plain_results
  - tests/servers/test_mcp.py:test_a_tool_gives_the_error_of_the_command
  - tests/servers/test_mcp.py:test_show_and_resolve_take_an_id_as_the_commands
implementation:
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# An MCP tool gives the result of its command

Each tool of the MCP server (spec 000074) must give the same result as the command of the same name. Its arguments have the names of the arguments of the command, for example `id` for `show` and `resolve`.

Reason: An agent gets the same answer through the shell and through MCP.

Test: `tests/ui/test_output.py`.
