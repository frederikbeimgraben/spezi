---
id: "000292"
title: Five commands end with the steps of spezi install
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/setup/test_kit.py:test_update_of_the_kit_runs_the_check
implementation:
  - src/spezi/setup/install.py
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# Five commands end with the steps of spezi install

`spezi init`, `spezi update`, `spezi add`, `spezi configure` and `spezi remove` must end with the steps of `spezi install` (spec 000083). For `spezi configure`, this is after it writes `spezi.toml`.

Reason: Each command leaves the project in the state of its settings. New rules can show errors, and the index shows the new rules.

Test: `tests/setup/test_kit.py`.
