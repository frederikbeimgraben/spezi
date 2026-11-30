---
id: "000205"
title: A pull request builds and tests the release
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - .github/workflows/release.yml
scope:
  - .github/workflows/release.yml
  - pyproject.toml
---

# A pull request builds and tests the release

Each pull request must run the release workflow (spec 000091) without the jobs `tests`, `pypi`
and `github`.

Reason: A pull request shows that the release builds, and it publishes nothing. The workflow
`spezi.yml` runs the tests of a pull request.

Test: `.github/workflows/release.yml`.
