---
id: "000285"
title: The flake input spezi names the commit of the lock
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_kit.py:test_init_shows_the_flake_hints
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/setup/devshell.py
  - src/spezi/cli.py
  - src/spezi/setup/install.py
  - src/spezi/data/
scope:
  - src/spezi/
---

# The flake input spezi names the commit of the lock

The input of the kit in the hint of `spezi init` (spec 000370) must be the line `inputs.spezi.url = "github:frederikbeimgraben/spezi/<commit>";`, with the commit of `spezi.lock`. The line must be below the comment `# The spezi command of the kit. The ref must be the commit in spezi.lock.`.

Reason: The program of the devShell is the kit of the copy.

Test: `tests/setup/test_kit.py`.
