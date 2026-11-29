---
id: "000259"
title: spezi update keeps flake.nix when flake is off
kind: functional
status: replaced
owner: frederikbeimgraben
updated: 2026-11-29
replaced_by:
  - "000369"
scope:
  - src/spezi/
  - spezi.toml
---

# spezi update keeps flake.nix when flake is off

`spezi update` must not change `flake.nix` when the switch `flake` is off (spec 000084).

Reason: A project without the switch manages its flake alone.

Test: Review.
