---
id: "000308"
title: spezi add copies the chosen transitive upstreams
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_transitive.py:test_add_with_recursive_copies_the_transitive_upstream
  - tests/setup/test_transitive.py:test_add_without_recursive_copies_no_transitive_upstream
  - tests/setup/test_transitive.py:test_add_with_recursive_gives_no_hint_for_transitive_upstreams
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi add copies the chosen transitive upstreams

`spezi add` must copy the transitive upstreams (spec 000092) that the user chooses (spec 000085).
It writes them as `transitive` to the table. With `-r` (also `--recursive`), it copies each transitive upstream without a question.

When `spezi add` asks no question about the transitive upstreams (with `-y` or without a terminal) and does not have `-r`, it copies no transitive upstream. It must then give this hint when `<repo>` has transitive upstreams:

`hint: <repo> has transitive upstreams without a copy: <names>; run spezi update <repo> <ref> -r to copy them`

`<names>` are the transitive upstreams, sorted and separated by `, `. `<ref>` is the ref of `<repo>` in `spezi.toml`.

Reason: With `-r`, a script copies the rules that the rules of `<repo>` refer to, without a question. Without `-r`, the hint tells the person which rules are missing and how to get them.

Test: `tests/setup/test_transitive.py`.
