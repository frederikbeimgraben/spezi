---
id: "000095"
title: A command loads only the libraries that it needs
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_startup.py:test_a_command_loads_no_server_library
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A command loads only the libraries that it needs

Only `spezi mcp` must load the Python package `mcp`. Only `spezi lsp` must load the Python
packages `lsprotocol` and `pygls`. Each other command must load none of these packages.

Reason: These packages need more than 1 second to load. Each command, `spezi --help` too, then
starts slowly, and the tests start the command many times.

Test: `tests/test_startup.py:test_a_command_loads_no_server_library`.
