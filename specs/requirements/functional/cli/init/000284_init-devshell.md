---
id: "000284"
title: spezi init shows how to add the devShell
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_kit.py:test_init_shows_the_flake_hints
implementation:
  - src/spezi/kit.py
  - src/spezi/devshell.py
  - src/spezi/cli.py
  - src/spezi/install.py
  - src/spezi/data/
scope:
  - src/spezi/
---

# spezi init shows how to add the devShell

`spezi init` must not write `flake.nix`, `flake.lock` or `.envrc`. After the changes, it must
show a hint for each missing part of the devShell with the program `spezi`:

| Case | Hint |
| --- | --- |
| No `flake.nix`, or `flake.nix` without the input `spezi` | The lines of the input (spec 000285) |
| No `flake.nix`, or `flake.nix` without `spezi.packages` | The package `spezi.packages.${system}.default` to add to the devShell |

Reason: Nix code has many forms, and `nix flake lock` loads `nixpkgs`, which takes a long time.
The person sets up the devShell alone.

Test: `tests/test_kit.py`.
