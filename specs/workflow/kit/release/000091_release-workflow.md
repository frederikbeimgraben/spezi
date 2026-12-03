---
id: "000091"
title: A tag publishes the package and the binaries
kind: workflow
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - .github/workflows/release.yml
  - pyproject.toml
  - flake.nix
  - src/spezi/setup/ide.py
scope:
  - .github/workflows/release.yml
  - pyproject.toml
---

# A tag publishes the package and the binaries

The kit must have a CI workflow `release.yml`. A push of a tag `v*` must publish a release with these jobs:

| Job | What it does |
| --- | --- |
| `vsix` | It builds the `.vsix` of the VS Code extension with `nix build .#vsix`. |
| `binary` | It builds one file `spezi` with PyInstaller `--onefile`, with the package data and the `.vsix`, for `linux-x86_64` on `ubuntu-latest`, `linux-arm64` on `ubuntu-24.04-arm` and `windows-x86_64` on `windows-latest`. The Linux binaries must run with glibc 2.17 or newer. Then it runs `spezi --help` and `spezi check` in the kit, and it runs the binary in an empty project (spec 000401). |
| `wheel` | It builds the sdist and the wheel of `spezi-kit`, with the `.vsix` in the package data. It installs the wheel and runs the program in an empty project (spec 000401). |
| `tests` | Only for a tag: it runs the workflow `spezi.yml`, which runs `spezi check`, the code checks and the tests of the kit. |
| `pypi` | Only for a tag: it publishes the files of the job `wheel` to PyPI with Trusted Publishing, in the environment `release`. |
| `github` | Only for a tag: it makes a GitHub release with the binaries and with the release notes that GitHub makes from the merged pull requests. |

Reason: A release needs no manual step. Each program of a release can install the VS Code extension.

Test: The workflow `release.yml` builds and tests the binaries and the wheel on each pull request.
