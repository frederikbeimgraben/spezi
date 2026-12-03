---
id: "000070"
title: spezi resolve prints the path of a rule
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/commands/test_queries.py:test_resolve_prints_the_path
  - tests/commands/test_queries.py:test_resolve_and_show_stop_for_a_long_form
  - tests/commands/test_queries.py:test_resolve_takes_the_name_of_the_project_itself
  - tests/commands/test_queries.py:test_resolve_at_a_ref_prints_the_path_now
implementation:
  - src/spezi/commands/queries.py
  - src/spezi/specs/project.py
scope:
  - src/spezi/
---

# spezi resolve prints the path of a rule

`spezi resolve <id>` must print the path of the spec file of the rule, relative to the root of the project, for example `specs/conventions/specs/format/000012_rule-id.md` for `000012`.
`<id>` is a short form (spec 000047). A short form with `repo` of `spezi.toml` names a rule of the project. With `@<ref>`, the command prints the path of the rule in the project now. For a different form, the command must stop with the error `'<id>' names no rule`.

Reason: An agent opens the file of a rule without a search.

Test: `tests/commands/test_queries.py`.
