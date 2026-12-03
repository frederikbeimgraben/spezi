---
id: "000263"
title: An unknown switch is an error
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_settings.py:test_a_bad_switch_stops_each_command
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

# An unknown switch is an error

A key of `[features]` that is not in the table of the switches (spec 000084) must be an error of `spezi.toml` (spec 000255). A value that is not `true` or `false` must also be an error.

Reason: A wrong letter in a switch name otherwise has no effect.

Test: `tests/setup/test_settings.py`.
