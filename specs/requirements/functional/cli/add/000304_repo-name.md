---
id: "000304"
title: A repository name has a host and one or more groups
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A repository name has a host and one or more groups

`<repo>` must have the form `<host>/<group>/.../<repo>` with one or more groups. When `<repo>`
ends in `.git`, `spezi add`, `spezi update` and `spezi remove` must remove this end. For example,
`example.com/team/rules.git` is `example.com/team/rules`.

Reason: The name is also the path of the copy (spec 000048). A person often copies the URL of a
clone, and git adds `.git` itself.

Test: Review.
