---
id: "000370"
title: spezi init shows how to add the devShell
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_kit.py:test_init_shows_the_flake_hints
  - tests/setup/test_kit.py:test_init_shows_no_flake_hint_without_a_flake
implementation:
  - src/spezi/setup/devshell.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi init shows how to add the devShell

After the changes, `spezi init` must show a hint for each missing part of the devShell with the program `spezi` (spec 000369), when the project has a `flake.nix`:

| Case | Hint |
| --- | --- |
| `flake.nix` without the input `spezi` | The lines of the input (spec 000285) |
| `flake.nix` without `spezi.packages` | The package `spezi.packages.${system}.default` to add to the devShell |

Without a `flake.nix`, the command must show none of these hints.

Reason: A person who uses Nix sees which lines to add. A project without a `flake.nix` gets the program in a different way, and the hints do not help there.

Test: `tests/setup/test_kit.py`.
