---
id: "000370"
title: spezi init shows how to add the devShell
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_kit.py:test_init_shows_the_flake_hints
implementation:
  - src/spezi/devshell.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi init shows how to add the devShell

After the changes, `spezi init` must show a hint for each missing part of the devShell with the
program `spezi` (spec 000369):

| Case | Hint |
| --- | --- |
| No `flake.nix`, or `flake.nix` without the input `spezi` | The lines of the input (spec 000285) |
| No `flake.nix`, or `flake.nix` without `spezi.packages` | The package `spezi.packages.${system}.default` to add to the devShell |

Reason: A person who uses Nix sees which lines to add.

Test: `tests/test_kit.py`.
