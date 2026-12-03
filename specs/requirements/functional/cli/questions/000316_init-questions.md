---
id: "000316"
title: The questions of spezi init
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_known.py:test_init_adds_the_chosen_known_repository
  - tests/ui/test_questions.py:test_init_writes_the_answers
  - tests/ui/test_questions.py:test_init_asks_the_switches_first
  - tests/ui/test_questions.py:test_init_without_ci_asks_no_forge
  - tests/ui/test_questions.py:test_the_repo_proposal_leaves_out_a_port_and_takes_a_lower_case_host
  - tests/setup/test_install.py:test_tracked_gives_a_folder_with_an_umlaut_as_it_is
  - tests/ui/test_questions.py:test_claude_without_agents_asks_again_with_the_last_answer
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# The questions of spezi init

`spezi init` must ask these questions in the order of the table:

| Question | Proposal |
| --- | --- |
| `[features]`, a checklist of the switches (spec 000084) | Each switch on. `claude` without `agents` asks again, with the switches of the last answer on. |
| The forge, only when `ci` is on and `--forge` is not given | The forge of `git remote origin` (spec 000287). With `ci` off, the project gets no forge, or the forge of `--forge`. |
| `base_ref` | The default branch of `origin` that git knows, else `origin/main` |
| `code_dirs`, a checklist of the top folders that git tracks, without hidden folders and `specs/` | The folders with a file of the default `code_suffixes` |
| `code_suffixes`, a checklist of the default types and the types in the chosen `code_dirs` | The types that the chosen `code_dirs` have. Without `code_dirs`, no question and the default types. |
| `repo`, the full name of the project | The name from the URL of `git remote origin`, else empty. Empty gives no `repo`. |
| The repositories to add: a checklist of the repositories of `repositories/` (spec 000381) with their `description` | None. Each chosen repository gets the `ref` that `spezi add` proposes (spec 000303), the folders of its `include` and each of its transitive upstreams (spec 000092), without a question. |
| The login of the user, only when `git config <forge>.user` has no value. Without a forge, the key is `spezi.user`. | Empty. A login goes to `git config --local` with the same key. |
| For a `CLAUDE.md` without `@AGENTS.md`: add the line? | No |

Reason: Each setting of a new project gets a proposal that fits most projects. The switches come first, because a part that is off needs no question. Only the CI job needs the forge.

Test: `tests/ui/test_questions.py`.
