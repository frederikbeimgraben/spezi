---
id: "000286"
title: The input spezi does not follow nixpkgs
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-11-29
replaced_by:
  - "000369"
scope:
  - src/spezi/
---

# The input spezi does not follow nixpkgs

The input `spezi` of `flake.nix` must not follow the input `nixpkgs` of the project.

Reason: The program then builds with the `nixpkgs` that the kit tested.

Test: Review.
