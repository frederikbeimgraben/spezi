---
id: "000267"
title: spezi configure sets one key without questions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/commands/test_configure.py:test_a_number_takes_only_the_digits_0_to_9
  - tests/commands/test_configure.py:test_a_number_can_be_the_highest_number_of_toml
  - tests/commands/test_configure.py:test_configure_checks_the_form_of_a_value
  - tests/commands/test_configure.py:test_configure_sets_a_switch
  - tests/commands/test_configure.py:test_configure_sets_ste_and_own
implementation:
  - src/spezi/commands/configure.py
  - src/spezi/setup/settings.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi configure sets one key without questions

`spezi configure <key> <value>` must set one key without questions. `<key>` is `repo`, `forge`, `base_ref`, `code_dirs`, `code_suffixes`, `max_elements`, `ste`, `own` or `features.<switch>`.
`<value>` has the plain form of its key: `true` or `false`, a whole number, a text, or a list with a comma between the entries, for example `src,lib`.

The command must stop with an error and change no file for a value of a wrong form:

| Key | Form of the value |
| --- | --- |
| `repo` | `<host>/<group>/.../<repo>` (spec 000304). |
| `code_suffixes` | Each entry starts with `.`, for example `.rs`. |
| `max_elements` | Only the digits `0` to `9`, a whole number from 1 to 9223372036854775807. |

Reason: A script or an agent sets one value with one command. TOML cannot hold a whole number above 9223372036854775807, and a file type without a dot also finds other names.

Test: `tests/commands/test_configure.py`.
