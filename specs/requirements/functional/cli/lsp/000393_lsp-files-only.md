---
id: "000393"
title: The language server checks only documents that are files
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/lsp.py
scope:
  - src/spezi/
---

# The language server checks only documents that are files

The language server (spec 000088) must check only a document with a URI of the scheme `file`.
For a different document, for example `untitled:Untitled-1`, the server sends no diagnostics and
gives no hover and no definition.

Reason: A document without a file is not part of the project. Its diagnostics would go to a file
that does not exist.

Test: `tests/test_lsp.py`.
