---
id: "000401"
title: Each built program runs in an empty project
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - .github/workflows/release.yml
scope:
  - .github/workflows/release.yml
---

# Each built program runs in an empty project

Each `binary` job and the job `wheel` (spec 000091) must run the built program in an empty git
repository, in this sequence:

1. `spezi init -y --forge github --raw`
2. `spezi check --raw`

Each command must end with the exit code 0. After step 1, the files
`specs/.templates/TEMPLATE.md` and `.claude/skills/spezi-write/SKILL.md` must be there.

Reason: A program that starts can still write no kit files. Only a run in a new project shows
this. The empty repository has no remote, thus the command gets the forge.

Test: `.github/workflows/release.yml`.
