---
id: "000300"
title: spezi update tells to set the flake input to the new commit
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_kit.py:test_update_shows_the_flake_hint
implementation:
  - src/spezi/setup/devshell.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi update tells to set the flake input to the new commit

`spezi update` must not change `flake.nix` and `flake.lock` (spec 000369). When `flake.nix` has the input `spezi` (spec 000285) with a different commit than the kit in `spezi.lock` after the update, the command must show this hint. It must show it also with `nothing to update` (spec 000351):

`hint: set the ref of the input spezi in flake.nix to <commit> and run nix flake update spezi`

Reason: The program of the devShell stays the kit of the copy, and the person changes the flake alone.

Test: `tests/setup/test_kit.py`.
