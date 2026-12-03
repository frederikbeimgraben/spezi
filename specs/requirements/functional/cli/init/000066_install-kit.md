---
id: "000066"
title: spezi init adds the kit to a project
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_known.py:test_init_adds_the_chosen_known_repository
  - tests/setup/test_kit.py:test_init_writes_the_kit_files
  - tests/setup/test_transitive.py:test_the_kit_offers_no_transitive_upstream
  - tests/test_program.py:test_init_takes_the_tag_of_the_own_commit
  - tests/test_program.py:test_init_without_a_tag_takes_the_own_commit_and_the_default_branch
  - tests/test_program.py:test_init_with_an_own_commit_that_the_kit_does_not_have_takes_the_highest_tag
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/setup/devshell.py
  - src/spezi/cli.py
  - src/spezi/setup/install.py
  - src/spezi/data/
scope:
  - src/spezi/
---

# spezi init adds the kit to a project

`spezi init [<dir>] [--forge github|gitlab|codeberg] [-y]` must add the kit to the project in `<dir>`, or in the current folder. It must write the answers to the questions (spec 000085) to `spezi.toml`. It must write these files:

| File | Content |
| --- | --- |
| `spezi.toml` | The settings, with the answers (spec 000085) and the `ref` of the kit (see the next table). |
| `spezi.lock` | The commit of the kit (see the next table) and the hash of the copy of the kit. The entry of each copy of a transitive upstream (spec 000082). |
| `specs/` | An empty folder for the rules of the project. |
| `specs/.upstream/github.com/frederikbeimgraben/spezi/` | The rules of the kit at this commit, with its `spezi.lock` (spec 000048). |
| `specs/.upstream/<repo>/` | The repositories that the user chooses (spec 000316) and their transitive upstreams. Each chosen repository gets a table `[upstream."<repo>"]` with `ref`, `include` and `transitive`, as `spezi add` writes it (spec 000068, 000092). The kit gets no transitive upstream. |
| `specs/.templates/` | The templates of the kit at this commit. |
| `.claude/skills/spezi-*` | The skills of the kit. |
| `.github/workflows/spezi.yml`, `.gitlab/ci/spezi.yml` or `.forgejo/workflows/spezi.yml` | The CI job for the forge (spec 000283). |
| `.gitlab-ci.yml` | Only for GitLab: the entry `- local: .gitlab/ci/spezi.yml` below `include:`, if it is not there. The other content stays. |
| `.mcp.json` | The MCP server `spezi`, with the command that starts the program (spec 000377). Other servers stay. |

The `ref` and the commit of the kit come from the own commit of the program (spec 000376):

| Case | `ref` | Commit |
| --- | --- | --- |
| The kit has the own commit, and a version tag (spec 000303) names it | This tag. When more tags name it, the tag with the highest version. | The own commit |
| The kit has the own commit, and no version tag names it | The default branch of the kit | The own commit |
| The program does not know its own commit, or the kit does not have it | The `ref` that `spezi add` proposes (spec 000303) | The commit that this `ref` names |

Reason: One command gives a project the same start as every other project. An older program can start a project also when the kit has a newer tag.

Test: `tests/setup/test_kit.py`.
