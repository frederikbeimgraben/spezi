---
id: "000291"
title: spezi install of a current project needs no network
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_install.py:test_install_of_a_current_project_needs_no_network
  - tests/setup/test_install.py:test_a_program_without_the_kit_files_installs_without_network
implementation:
  - src/spezi/setup/install.py
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi install of a current project needs no network

`spezi install` must not use the network when all these conditions are true:

- Each copy agrees with `spezi.lock`.
- This program is the kit at the commit of `spezi.lock`.
- No template and no skill is missing, or the program holds these files (spec 000398).

Reason: A fresh clone of a current project installs without network access.

Test: `tests/setup/test_install.py`.
