---
id: "000090"
title: The CI migrates demo projects from each migration
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - .github/workflows/migrations.yml
  - .github/scripts/migration-demo.sh
  - .github/scripts/migration_starts.py
scope:
  - src/spezi/setup/migrations/
  - .github/
---

# The CI migrates demo projects from each migration

The kit must have a CI workflow that runs on each pull request and on each push to `main`. For each start commit (spec 000203), the workflow must migrate three demo projects:

| Demo | Before the migration |
| --- | --- |
| `kit` | The kit at the start commit, without the keys `repo` and `own` and with the kit at the start commit as an upstream entry in `spezi.toml`. |
| `init` | An empty git repository in which the program of the start commit ran `spezi init`. |
| `replaces` | The demo `init`, migrated with `spezi install`. Then two project specs with `status: approved` replace `github.com/frederikbeimgraben/spezi:000002` and `github.com/frederikbeimgraben/spezi:000003`. The two runs of `spezi install` (spec 000204) come after this step. |

Reason: A change of the kit can break a migration that ran before. Without `repo`, the demo `kit` is a different project, because a project does not copy itself (spec 000396). No different project copies the demo `kit`, so it has no `own` (spec 000159). The demo `replaces` shows that the skills stay valid when a project replaces a rule of the kit (spec 000355).

Test: `.github/workflows/migrations.yml`.
