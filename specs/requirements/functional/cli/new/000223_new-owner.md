---
id: "000223"
title: spezi new takes the owner from the option or from git
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/commands/test_new.py:test_new_takes_the_owner_from_git
  - tests/commands/test_new.py:test_new_stops_without_an_owner
  - tests/commands/test_new.py:test_new_takes_spezi_user_without_forge
implementation:
  - src/spezi/commands/new.py
scope:
  - src/spezi/
---

# spezi new takes the owner from the option or from git

`spezi new` must take the owner from `--owner`, else from `git config <forge>.user`. Without `forge` in `spezi.toml`, the key is `spezi.user`. Without an owner, the command must stop with an error and write no file.

Reason: Each spec has an owner who approves it (spec 000009).

Test: `tests/commands/test_new.py`.
