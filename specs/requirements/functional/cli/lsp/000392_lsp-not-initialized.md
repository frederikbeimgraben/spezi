---
id: "000392"
title: The language server answers a request before initialize with -32002
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/servers/test_lsp.py:test_a_request_before_initialize_gets_the_error_32002
implementation:
  - src/spezi/servers/lsp.py
scope:
  - src/spezi/
---

# The language server answers a request before initialize with -32002

When a request comes before the request `initialize`, the language server (spec 000088) must answer it with the error `-32002` (`ServerNotInitialized`). The server must not do the request.
The server must ignore a notification that comes before `initialize`.

Reason: The Language Server Protocol 3.17 gives these rules. An editor sees the cause of the error, not an error in the server.

Test: `tests/servers/test_lsp.py`.
