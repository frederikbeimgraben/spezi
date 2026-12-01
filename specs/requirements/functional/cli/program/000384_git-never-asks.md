---
id: "000384"
title: Git never asks for a user name or a password
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_program.py:test_git_never_asks_for_a_password
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi
---

# Git never asks for a user name or a password

Each command of `spezi` must run git with the environment variable `GIT_TERMINAL_PROMPT=0`, also when the variable has a different value. Git must not wait for input. When git needs a user name or a password and no credential helper gives it, the command must stop with the error of git.

Reason: A wrong repository name makes git ask for a user name in the terminal, also with `-y`.
In the menu of `spezi configure`, git asks at each key, because the check of the repository name runs `git ls-remote`.

Test: `tests/test_program.py`.
