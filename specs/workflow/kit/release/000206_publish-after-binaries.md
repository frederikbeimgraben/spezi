---
id: "000206"
title: The release publishes only after each binary and the wheel pass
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

# The release publishes only after each binary and the wheel pass

The jobs `pypi` and `github` (spec 000091) must start only after each `binary` job and the job
`wheel` are correct. When a test of a binary or of the wheel fails, the workflow must publish
nothing.

Reason: A program that does not start, or that writes no kit files, does not get out.

Test: `.github/workflows/release.yml`.
