---
id: "000387"
title: spezi add names the repository in its message
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi
---

# spezi add names the repository in its message

After `spezi add`, the message of the command (spec 000083) must be
`added <repo> at <commit>`.

Reason: `spezi update` names the repository too. After some commands in a row, the message tells
which repository is new.

Test: `tests/test_kit.py`.
