---
id: "000383"
title: A command outside a project stops
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/test_program.py:test_a_command_outside_a_project_stops
implementation:
  - src/spezi/specs/project.py
scope:
  - src/spezi
---

# A command outside a project stops

When no folder from the current folder upward holds `spezi.toml`, each command other than `spezi init` and `spezi lsp` (spec 000088) must stop with this line and exit code 1:

`no spezi.toml here or above; run spezi init`

The command must not write a file. `--help` stays as it is.

Reason: Without `spezi.toml`, a command has no `repo`, no upstreams and no switches. It must not write `AGENTS.md` or `specs/README.md` into a folder that is no project.

Test: `tests/test_program.py`.
