---
id: "000377"
title: The entries of the servers use the way the program started
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/ide.py
  - src/spezi/kit.py
scope:
  - src/spezi/
---

# The entries of the servers use the way the program started

The entry `spezi` in `.mcp.json` (spec 000066) and `server.json` (spec 000331) must start the
program in the same way as the command that writes them:

| The program that runs | Command of the entry |
| --- | --- |
| It is the program `spezi` on `PATH`. | `spezi` |
| It is below `/nix/store/` and it is not the program `spezi` on `PATH`. | `nix run github:frederikbeimgraben/spezi/<commit> --`, with the kit commit of `spezi.lock` |
| It is a different program. | The absolute path of the program |

The words `mcp` or `lsp` follow the command. In the kit itself, the entry in `.mcp.json` stays
`nix run . -- mcp` (spec 000083).

Reason: The program runs on each common Linux distribution, also without Nix. A path below
`/nix/store/` can go away after a garbage collection.

Test: `tests/test_install.py`.
