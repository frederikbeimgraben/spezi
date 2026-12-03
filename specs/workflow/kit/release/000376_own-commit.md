---
id: "000376"
title: Each build of the program knows its own commit
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - .github/workflows/release.yml
  - flake.nix
  - pyproject.toml
  - src/spezi/specs/project.py
scope:
  - .github/workflows/release.yml
  - flake.nix
  - pyproject.toml
---

# Each build of the program knows its own commit

Each build of the program must know the commit of the kit that it comes from, its own commit:

| Build | Where the commit comes from |
| --- | --- |
| The Nix package | The flake sets it from the commit of the flake. |
| The package on PyPI, job `pypi` (spec 000091) | The job writes the commit into the package before it builds it. |
| Each binary, job `binary` (spec 000091) | The job writes the commit into the package before it builds the binary. |

A build from a checkout with changes that are not committed does not know its own commit.

Reason: The limit (spec 000371) needs the own commit, also without Nix.

Test: `.github/workflows/release.yml`.
