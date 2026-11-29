---
id: "000369"
title: spezi writes no flake
kind: decision
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
replaces:
  - "000284"
  - "000286"
  - "000301"
  - "000259"
implementation:
  - src/spezi/devshell.py
  - src/spezi/cli.py
  - src/spezi/install.py
  - src/spezi/project.py
scope:
  - src/spezi/
---

# spezi writes no flake

`spezi` must not write `flake.nix`, `flake.lock` or `.envrc` in a project. It must only show
hints with the lines to add (spec 000370, 000300).

## Context

`spezi init` wrote a new `flake.nix` with a devShell and ran `nix flake lock`. This command
loads the newest `nixpkgs`, so `spezi init` took a long time after the answer yes. `spezi update`
changed the input of the kit in `flake.nix` and ran `nix flake update spezi`. The program must
also work on a computer without Nix.

## Decision

`spezi init` and `spezi update` do not change `flake.nix`, `flake.lock` or `.envrc`. `spezi init`
shows how to add the input of the kit and its package to the devShell. `spezi update` shows the
new commit for the input when the input has a different commit. The switches `flake` and `envrc`
of `[features]` go away. A file that an older kit wrote stays as it is.

## Alternatives

| Alternative | Cause to not choose it |
| --- | --- |
| Lock `nixpkgs` at the commit in the `flake.lock` of the kit. | `spezi` still needs Nix, and Nix code has many forms. |
| Write `flake.nix` without `flake.lock`. | The first `nix develop` loads `nixpkgs` then, and the files still need Nix. |
| Write `flake.lock` without Nix. | The hashes of Nix need much code that must agree with each version of Nix. |

## Consequences

`spezi init` is fast and runs without Nix. A person who uses Nix adds the input and the package
to the devShell, and sets the commit of the input after `spezi update`.

Reason: The program works on a computer without Nix, and a project keeps control of its Nix
files.

Test: Review.
