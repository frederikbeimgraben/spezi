---
id: "000374"
title: A program without its own commit has no limit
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

# A program without its own commit has no limit

When this program does not know its own commit (spec 000376), `spezi update` and `spezi add`
must take the commits without the limit (spec 000371). They must show this hint:

`hint: this program does not know its kit commit; it can take commits that it cannot read`

Reason: A program from a changed working tree has no commit, and it must still work.

Test: `tests/test_program.py`.
