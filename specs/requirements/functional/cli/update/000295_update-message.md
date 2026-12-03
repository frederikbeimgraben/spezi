---
id: "000295"
title: spezi update gives one line for each repository
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - tests/setup/test_kit.py:test_update_without_arguments_updates_each_repository
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/setup/devshell.py
scope:
  - src/spezi/
---

# spezi update gives one line for each repository

After the answer yes to `Run?` (spec 000350), the message of `spezi update` must have one line for each repository, in the order of the update:

| Case | Line |
| --- | --- |
| The new commit is the commit of `<repo>` in `spezi.lock` before the command. | `<repo> is up to date at <commit>` |
| Else | `updated <repo> to <commit>` |

Reason: The person sees which repository changed.

Test: `tests/setup/test_kit.py`.
