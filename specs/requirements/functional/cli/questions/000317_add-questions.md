---
id: "000317"
title: The questions of spezi add
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_known.py:test_add_without_a_repository_offers_the_known_ones
  - tests/setup/test_known.py:test_add_marks_an_added_repository
  - tests/setup/test_known.py:test_add_without_a_repository_and_a_terminal_prints_the_list
  - tests/ui/test_questions.py:test_add_asks_for_the_folders
  - tests/ui/test_questions.py:test_a_typed_ref_that_does_not_exist_asks_again
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# The questions of spezi add

`spezi add` must ask these questions:

| Question | Proposal |
| --- | --- |
| `<repo>`, when it is not given: a choice of the repositories of `repositories/` (spec 000381) with their `description`, and `other repository` as the last choice. A repository of `spezi.toml` has the mark `(added)` and is not a choice. | None. For `other repository`, the command asks for the name, checks it with `git ls-remote` and asks again for a bad name. Without a terminal, the command prints each repository of the list with its `description` and stops with exit code 2. |
| `<ref>`, when it is not given: one of the 10 tags with the highest version, the default branch, or a typed ref | The tag with the highest version (spec 000303). For a typed ref that is no tag or branch of `<repo>` and no full commit, the command shows the error and asks again. |
| The folders to copy, when `--include` is not given: a checklist of the kind folders and their direct folders | For a repository of the list, the folders of its `include`. Else all folders. All folders give no `include`. |
| The transitive upstreams to copy (spec 000092), when `-r` is not given: a checklist of the repositories in the `spezi.lock` of `<repo>` without `repo` and without a repository of `spezi.toml` | None. With `-r`, all without a question. |

Reason: The person chooses the version and the part of the rules to copy.

Test: `tests/ui/test_questions.py`.
