---
id: "000381"
title: The kit lists the known repositories in repositories/
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_known.py:test_read_known_reads_each_file_sorted
  - tests/setup/test_known.py:test_read_known_names_a_file_without_include
  - tests/setup/test_known.py:test_the_kit_lists_spezi_python_and_spezi_functional
implementation:
  - src/spezi/setup/known.py
  - src/spezi/setup/kit.py
scope:
  - src/spezi
---

# The kit lists the known repositories in repositories/

The kit repository must have a folder `repositories/` with one TOML file for each known repository. The name of the file is `<name>.toml`, with the last part of the repository name.
A file must have these keys:

| Key | Value |
| --- | --- |
| `repo` | The full name of the repository, `<host>/<group>/.../<repo>` |
| `description` | One sentence that tells what the rules of the repository are for |
| `include` | The folders to copy, as for `--include` (spec 000305) |

Example `repositories/spezi-python.toml`:

```toml
repo = "github.com/frederikbeimgraben/spezi-python"
description = "The style rules for Python code."
include = ["style/python/"]
```

`spezi add` and `spezi init` must read the files from the default branch of the kit repository (spec 000317, 000316).

Reason: A person finds the known repositories without their names. A new repository comes with a pull request of one file to the kit, and two such pull requests do not conflict.

Test: `tests/setup/test_known.py`.
