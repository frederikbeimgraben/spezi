---
id: "000268"
title: spezi configure stops for a bad key or value
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/commands/test_configure.py:test_configure_stops_for_a_bad_value
  - tests/commands/test_configure.py:test_configure_stops_for_claude_without_agents
implementation:
  - src/spezi/commands/configure.py
  - src/spezi/setup/settings.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi configure stops for a bad key or value

`spezi configure <key> <value>` must stop with an error and change no file in these cases:

- `<key>` is not one of the keys (spec 000267).
- `<value>` has a different form.
- The value breaks a rule (spec 000078, 000084).

Reason: A wrong value never goes to the file.

Test: `tests/commands/test_configure.py`.
