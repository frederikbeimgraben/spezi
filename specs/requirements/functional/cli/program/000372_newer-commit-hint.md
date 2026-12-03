---
id: "000372"
title: update and add show the newer commit that they do not take
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_program.py:test_update_shows_the_newer_commit_that_it_does_not_take
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# update and add show the newer commit that they do not take

When the newest commit of `ref` is not a commit that this program can read (spec 000371), `spezi update` and `spezi add` must show this hint for the upstream:

`hint: <repo> has a newer commit <commit>; this program cannot read it, load a newer program`

`<commit>` is the newest commit of `ref`.

Reason: The person sees that there are newer rules, and what to do to get them.

Test: `tests/test_program.py`.
