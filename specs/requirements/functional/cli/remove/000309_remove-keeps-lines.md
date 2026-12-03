---
id: "000309"
title: spezi remove keeps the other lines of spezi.toml
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/commands/test_configure.py:test_remove_keeps_the_comments_of_the_other_tables
  - tests/commands/test_configure.py:test_add_then_remove_gives_the_same_text
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
  - src/spezi/setup/settings.py
scope:
  - src/spezi/
---

# spezi remove keeps the other lines of spezi.toml

`spezi remove` must keep each line of `spezi.toml` outside the table of `<repo>`.

Reason: The other settings and the comments of a person stay.

Test: `tests/commands/test_configure.py`.
