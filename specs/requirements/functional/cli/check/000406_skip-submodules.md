---
id: "000406"
title: spezi check skips a nested git repository
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/checks/test_check.py:test_check_skips_a_nested_git_repository
  - tests/checks/test_check.py:test_nested_finds_a_file_of_a_submodule
implementation:
  - src/spezi/checks/check.py
  - src/spezi/servers/lsp.py
scope:
  - src/spezi/
---

# spezi check skips a nested git repository

`spezi check` must not read a file in a folder of `code_dirs` that has its own `.git` below the root of the project. An example is a git submodule. The language server (spec 000088) also gives no diagnostic for such a file.

Reason: The code of a different repository does not follow the rules of the project, and the project cannot change it.

Test: `tests/checks/test_check.py`.
