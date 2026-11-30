---
id: "000206"
title: The release publishes only after the binaries, the wheel and the tests pass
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

# The release publishes only after the binaries, the wheel and the tests pass

The jobs `pypi` and `github` (spec 000091) must start only after each `binary` job, the job
`wheel` and the job `tests` are correct. When a test of a binary, of the wheel or of the kit
fails, the workflow must publish nothing.

Reason: A program that does not start, or that writes no kit files, does not get out. A tag on a
commit with a test that fails publishes nothing.

Test: `.github/workflows/release.yml`.
