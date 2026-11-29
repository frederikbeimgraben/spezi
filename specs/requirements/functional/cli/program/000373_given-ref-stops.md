---
id: "000373"
title: A given ref that this program cannot read stops the command
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A given ref that this program cannot read stops the command

When `<ref>` on the command line of `spezi update <repo> <ref>` or `spezi add <repo> <ref>`
names a commit that this program cannot read (spec 000371), the command must stop with this
error:

`<repo> at <commit> needs a newer program`

It then changes no file.

Reason: A person who gives a ref wants that commit and no other commit.

Test: `tests/test_program.py`.
