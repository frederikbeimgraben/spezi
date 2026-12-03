---
id: "000078"
title: spezi.toml holds the settings of the spezi command
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/commands/test_configure.py:test_a_file_type_without_a_dot_stops_each_command
  - tests/setup/test_settings.py:test_a_bad_setting_stops_each_command
  - tests/setup/test_settings.py:test_init_writes_the_settings_without_comments
  - tests/setup/test_settings.py:test_an_unknown_key_of_a_copy_stops_each_command
  - tests/setup/test_settings.py:test_a_missing_forge_is_no_forge
implementation:
  - src/spezi/specs/project.py
  - src/spezi/data/spezi.toml
scope:
  - src/spezi/
  - spezi.toml
---

# spezi.toml holds the settings of the spezi command

`spezi` must read its settings from `spezi.toml` in the root of the project. Each key is optional and must have this type and default:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `repo` | string | none | The full name of the project, `<host>/<group>/.../<repo>` (spec 000047). A transitive upstream of this name gets no copy (spec 000092). |
| `forge` | string | none | `github`, `gitlab` or `codeberg` (spec 000066). Without `forge`, the project has no forge, and `features.ci` must be `false` (spec 000255). |
| `base_ref` | string | `origin/main` | The base branch (spec 000122). |
| `code_dirs` | list of strings | `[]` | The folders with code that refers to rules (spec 000017). |
| `code_suffixes` | list of strings | `.py`, `.ts`, `.js`, `.go`, `.rs`, `.java`, `.kt`, `.nix`, `.sh` | The file types in `code_dirs`. Each file type starts with `.`. |
| `max_elements` | whole number from 1 to 9223372036854775807 | `25` | The highest count of elements in one diagram (spec 000037). |
| `ste` | true or false | `true` | `false` turns off the check of the rules of ASD-STE100 (spec 000093). |
| `own` | list of strings | `[]` | The folders below `specs/` with the rules of this repository only. A copy of the repository leaves them out (spec 000159). |
| `[features]` | table | each switch `true` | The switches of the optional parts of the kit (spec 000084). |
| `[upstream."<repo>"]` | table | none | One table for each direct upstream (spec 000048, 000082, 000092). It holds `ref` (string: a tag, a branch or a commit), the optional `include` (list of strings) and the optional `transitive` (list of strings). |

Reason: One table tells every key.

Test: `tests/setup/test_settings.py`.
