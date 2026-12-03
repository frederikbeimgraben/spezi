---
id: "000274"
title: spezi check finds a block that is not current
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/setup/test_settings.py:test_check_finds_a_block_that_is_not_current
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/cli.py
  - src/spezi/setup/migrations/m0003_agents_marker.py
scope:
  - src/spezi/
  - AGENTS.md
  - CLAUDE.md
---

# spezi check finds a block that is not current

`spezi check` must show an error when the block in `AGENTS.md` (spec 000079) is not current.

Reason: The file stays current with the specs.

Test: `tests/setup/test_settings.py`.
