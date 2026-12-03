"""Migration 8: remove the switches `flake` and `envrc` from `spezi.toml` (spec 000369).

The kit writes no flake and no `.envrc` any more, so the two switches of `[features]` have no
part. The migration removes them and keeps the other keys and the comments. The files
`flake.nix`, `flake.lock` and `.envrc` stay as they are.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import cast

import tomlkit

from spezi.changes import write_text
from spezi.specs.project import CONFIG_NAME, OLD_FEATURES

COMMIT = "6ff756906382eaccb5126ca778b2dc3b7822da55"
DESCRIPTION = "remove the switches flake and envrc from spezi.toml"


def _without_switches(text: str) -> str:
    """Return the text of `spezi.toml` without the switches `flake` and `envrc`.

    Args:
        text: The text of `spezi.toml`.

    Returns:
        The new text.
    """
    document = tomlkit.parse(text)
    features = cast("MutableMapping[str, object]", document).get("features")
    if isinstance(features, MutableMapping):
        table = cast("MutableMapping[str, object]", features)
        for name in OLD_FEATURES:
            table.pop(name, None)
    return tomlkit.dumps(document)


def project(root: Path) -> None:
    """Remove the switches `flake` and `envrc` from `spezi.toml` of a project.

    Args:
        root: The root of the project.
    """
    path = root / CONFIG_NAME
    if path.is_file():
        text = path.read_text(encoding="utf-8")
        new = _without_switches(text)
        if new != text:
            write_text(path, new)


def copy(folder: Path) -> None:
    """Change nothing: a copy holds only the `specs/` folder, without `spezi.toml`.

    Args:
        folder: The folder of the copy.
    """
