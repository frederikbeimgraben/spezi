---
id: "000397"
title: spezi init below the root of git turns the CI job off
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_questions.py:test_init_in_a_subfolder_turns_ci_off
  - tests/ui/test_questions.py:test_init_in_a_subfolder_does_not_offer_ci
implementation:
  - src/spezi/setup/kit.py
scope:
  - src/spezi/
---

# spezi init below the root of git turns the CI job off

When the folder of `spezi init` (spec 000066) is not the root of its git repository, these rules must apply:

- `init` shows the warning below before the questions, and with the hints after the run. Both paths are absolute.
- The checklist of the parts of the kit (spec 000316) does not have `ci`. `init` writes `features.ci = false`.
- The other parts, for example `.claude`, the skills and `.mcp.json`, go into the folder as usual.

The warning:

```text
warning: <folder> is not the root of the git repository <root>; features.ci is off, because the forge runs only the CI files in the root
```

Outside a git repository, these rules do not apply.

Reason: A forge runs only the CI files in the root of the repository. Claude Code reads `.claude` in the folder where it starts, so a project in a folder of a monorepo keeps it.

Test: `tests/ui/test_questions.py`.
