---
id: "000349"
title: spezi update and spezi add run first in a temporary copy
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
implementation: null
scope:
  - src/spezi/
---

# spezi update and spezi add run first in a temporary copy

`spezi update` and `spezi add` must first run in a temporary copy of the project. The copy
holds each file of the project that git does not ignore.

The trial run does all steps of the command: the copies, the transitive upstreams, the kit
files, `flake.lock`, the index and `AGENTS.md`. A file that is the same in the project and in the
copy after the trial run is not a change.

After the answer yes to `Run?` (spec 000350), the command must write the changes of the trial
run into the project, and no other change.

Reason: The summary shows each change before it happens, also the changes of migrations and of
the kit files.

Test: `tests/test_questions.py`.
