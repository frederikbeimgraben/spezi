---
id: "000371"
title: update and add take only commits that this program can read
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_program.py:test_update_takes_the_newest_kit_commit_that_the_program_can_read
  - tests/test_program.py:test_add_takes_the_newest_commit_that_the_program_can_read
  - tests/test_program.py:test_update_skips_an_upstream_commit_with_a_newer_kit
  - tests/test_program.py:test_update_skips_a_commit_with_a_transitive_upstream_with_a_newer_kit
implementation:
  - src/spezi/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# update and add take only commits that this program can read

`spezi update` and `spezi add` must take for each upstream only a commit that this program can
read. The own commit is the commit of the kit that this program comes from (spec 000376).

| Upstream | This program can read a commit when |
| --- | --- |
| The kit | The commit is the own commit or an ancestor of the own commit. |
| A different repository | Its `spezi.lock` names no commit of the kit, or names the own commit or an ancestor of the own commit. The same must be true for each transitive upstream that the command copies at the commit in that `spezi.lock` (spec 000092). |

When the command line gives no `<ref>`, the command must take the newest commit in the history
of `ref` that this program can read.

The limit applies to all that the command copies from the kit: the rules, the templates, the
skills and the files below `src/spezi/data/`.

Reason: The files of a newer kit can need a newer program.

Test: `tests/test_program.py`.
