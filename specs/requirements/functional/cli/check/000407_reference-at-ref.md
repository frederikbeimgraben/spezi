---
id: "000407"
title: spezi check checks a reference at a ref
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-01
implementation: null
scope:
  - src/spezi/
---

# spezi check checks a reference at a ref

`spezi check` must check a reference with `@<ref>` (spec 000047) in this way:

- Different repository: when `<ref>` is the `ref` of the repository in `spezi.toml`, the check is the same as for a reference without a ref. Else the check covers only the form of the reference.
- Same repository: the rule must exist in the commit of `<ref>` in the local git, with the status `draft` or `approved` in this commit. When git does not know `<ref>`, the check gives a warning.

In the front matter, a ref is only information. A key such as `replaces` applies to the rule with this number, as without the ref.

Reason: A reference with a ref names an old text of a rule on purpose. The check finds a wrong number without access to the network.

Test: `tests/test_check.py`.
