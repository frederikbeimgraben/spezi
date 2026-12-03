---
id: "000402"
title: A demo from init updates with --yes
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - .github/scripts/migration-demo.sh
scope:
  - src/spezi/setup/migrations/
  - src/spezi/setup/kit.py
  - .github/
---

# A demo from init updates with --yes

For each start commit, the migration workflow (spec 000090) must also run `spezi update kit <commit> --yes` in a copy of the demo `init` before its migration. The program and `<commit>` come from the pull request. The run is correct only when `spezi update` ends with the exit code 0 and a `spezi install` after it changes no file.

Reason: `spezi update` compares the files of the kit in the project with the kit at the commit of `spezi.lock`. A migration changes these files. Only a run of `spezi update` shows a wrong comparison.

Test: `.github/scripts/migration-demo.sh`.
