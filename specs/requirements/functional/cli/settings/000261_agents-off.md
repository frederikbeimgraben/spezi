---
id: "000261"
title: With agents off, spezi check skips the block
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_settings.py:test_check_skips_the_block_with_agents_off
implementation:
  - src/spezi/specs/project.py
  - src/spezi/setup/install.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/devshell.py
  - src/spezi/checks/check.py
  - src/spezi/data/spezi.toml
scope:
  - src/spezi/
  - spezi.toml
---

# With agents off, spezi check skips the block

When the switch `agents` is off (spec 000084), `spezi check` must not check the block in `AGENTS.md`.

Reason: Without the part, the project has no block.

Test: `tests/setup/test_settings.py`.
