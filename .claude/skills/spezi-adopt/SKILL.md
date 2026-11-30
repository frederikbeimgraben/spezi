---
name: spezi-adopt
description: Add the spec format of frederikbeimgraben/spezi to a new or an existing project, or update a project to a newer version of the kit. Use when a project has no specs/ folder yet, or has its own spec format.
---

# Add the spec format to a project

`spezi` is the command of the kit. There are three ways to run it:

- With Nix: `nix run github:frederikbeimgraben/spezi/<commit> -- <command>`, with the commit of
  the kit in `spezi.lock`.
- With pip: `pip install spezi-kit`, then `spezi <command>`.
- With a binary: load `spezi-linux-x86_64`, `spezi-linux-arm64` or `spezi-windows-x86_64.exe`
  from <https://github.com/frederikbeimgraben/spezi/releases>, then run it as `spezi <command>`.

## New project, or a project without `specs/`

1. Run `spezi init` in the project root. With Nix:

   ```sh
   nix run github:frederikbeimgraben/spezi -- init
   ```

   `init` asks for the settings and writes `spezi.toml` and `spezi.lock`. It makes `specs/` and
   puts the rules of the kit in `specs/.upstream/github.com/frederikbeimgraben/spezi/` as an
   unchanged copy (spec 000048). It copies the templates to `specs/.templates/` and the skills to
   `.claude/skills/`. It writes the CI file (`.github/workflows/spezi.yml`,
   `.gitlab/ci/spezi.yml`, included from `.gitlab-ci.yml`, or `.forgejo/workflows/spezi.yml`),
   the MCP server `spezi` in `.mcp.json`, the block with the rules for agents in `AGENTS.md` and
   the import in `CLAUDE.md`. It finds the forge in `git remote origin`. Give
   `--forge github`, `--forge gitlab` or `--forge codeberg` if it cannot. `-y` takes each
   proposal without a question.

2. To change a setting later, run `spezi configure`.
3. Commit and open a pull request.
4. The project numbers its own rules from `000001`. A reference to a kit rule has the form
   `github.com/frederikbeimgraben/spezi:<number>` (spec 000047).

## Project with its own `specs/`

1. Move the files in `specs/` that are not rules out of `specs/` (spec 000051).
2. Run `spezi init`. It keeps each file of the kit that exists. It stops if
   `spezi.toml` exists.
3. Compare the rules of the project with the kit rules in `specs/.upstream/`. If a project rule
   contradicts a kit rule, ask the owner which one applies. Replace the kit rule with
   `replaces`, or change the project rule (spec 000050).
4. Move the project specs to the kind folders (spec 000004). A moved rule keeps its number (spec 000014).

## Update the kit

1. Run `spezi update kit`. It resolves the `ref` of the kit in `spezi.toml` again. To change the
   version, run `spezi update kit <ref>`. It replaces the copy, the templates, the skills, the CI
   file and the MCP server entry, and writes the new commit to `spezi.lock` (spec 000048, 000082).
   `spezi update` without arguments does this for each repository of `spezi.toml`.
2. Read the diff of the copy. Replace a new rule that must not apply with `replaces` (spec 000049),
   and fix each error. Open a pull request.

The rules of a different repository: `spezi add <repo> [<ref>]` adds a copy, and
`spezi update <repo> [<ref>]` replaces it. `spezi add` without `<repo>` offers the known
repositories. After a clone, or when a file of the kit is missing, run
`spezi install`. It changes no version. `<repo>` is the full path, with each GitLab subgroup.
To take only some rules, add `--include <folder>` once for each folder below `specs/`, for
example `--include style/python/`.
