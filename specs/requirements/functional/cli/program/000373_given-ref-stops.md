---
id: "000373"
title: A given ref that this program cannot read stops the command
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_program.py:test_update_with_a_ref_that_the_program_cannot_read_stops
  - tests/test_program.py:test_add_with_a_ref_that_the_program_cannot_read_stops
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A given ref that this program cannot read stops the command

When `<ref>` on the command line of `spezi update <repo> <ref>` or `spezi add <repo> <ref>` names a commit that this program cannot read (spec 000371), the command must stop with this error:

`<repo> at <commit> needs a newer program`

It then changes no file.

Reason: A person who gives a ref wants that commit and no other commit.

Test: `tests/test_program.py`.
