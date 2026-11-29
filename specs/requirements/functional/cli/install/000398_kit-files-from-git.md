---
id: "000398"
title: A program without the kit files loads them from the kit repository
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation: null
scope:
  - src/spezi/
---

# A program without the kit files loads them from the kit repository

`spezi install` writes each missing template and each missing skill (spec 000083). When the
program does not hold the templates and the skills of the kit, the command must load them from
the kit repository. It loads them at the kit commit of `spezi.lock`. The Nix package holds these
files. The package from PyPI and each binary (spec 000091) do not hold them.

Reason: A project gets the same templates and skills from each build of the program. The files
agree with the kit commit of the project.

Test: `tests/test_install.py`.
