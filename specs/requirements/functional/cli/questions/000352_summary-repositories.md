---
id: "000352"
title: The summary gives one part for each repository
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/ui/test_questions.py:test_update_shows_the_summary_and_asks_run_one_time
  - tests/ui/test_questions.py:test_add_shows_the_new_repository
implementation:
  - src/spezi/setup/review.py
scope:
  - src/spezi/
---

# The summary gives one part for each repository

The summary of `spezi update` and `spezi add` (spec 000320) must give one part for each direct upstream of the command, in the order of the command. Then it must give one part for each transitive upstream (spec 000092), sorted by repository.

The first line of a part is:

| Case | Line |
| --- | --- |
| Direct upstream, the commit and the rules do not change | `<repo> is up to date at <commit>` |
| Transitive upstream, the commit and the rules do not change | `<repo> is up to date at <commit> via <direct>` |
| Direct upstream, else | `<repo>: <old ref> (<old commit>) -> <new ref> (<new commit>)` |
| Transitive upstream, else | `<repo>: <old commit> -> <new commit> via <direct>` |

`<commit>` is the full commit. `<old commit>` and `<new commit>` are the first 12 characters of the commit. A value that does not exist before or after the command is `-`. `<direct>` is the list `via` of `spezi.lock` (spec 000082) after the command, separated by `, `. For a removed transitive upstream, it is the list before the command.

Below the first line of a changed repository, each new, changed and removed rule has one line `  <A|M|D> <number> <title>`, sorted by number. Without such a rule, the line is `  no rule changes`.

Reason: The person sees which repository changes, also a transitive upstream.

Test: `tests/ui/test_questions.py`.
