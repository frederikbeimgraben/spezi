"""Show how to add the program `spezi` to the devShell of a project (spec 000370, 000300).

The kit writes no `flake.nix`, no `flake.lock` and no `.envrc`. For a missing part it returns a
hint with the lines to add.
"""

from __future__ import annotations

import re
from pathlib import Path

_FLAKE = "flake.nix"
_INPUT = re.compile(r'"github:frederikbeimgraben/(?:spezi|specs)(?:/[^"?]*)?"')
_INPUT_LINES = (
    "  # The spezi command of the kit. The ref must be the commit in spezi.lock.\n"
    '  inputs.spezi.url = "github:frederikbeimgraben/spezi/{ref}";'
)
_PACKAGE = "spezi.packages.${system}.default"


def _flake_text(root: Path) -> str:
    """Return the text of `flake.nix`, or empty without the file.

    Args:
        root: The root of the project.

    Returns:
        The text.
    """
    path = root / _FLAKE
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def init_hints(root: Path, ref: str) -> tuple[str, ...]:
    """Return a hint for each missing part of the devShell with the program (spec 000370).

    A project without `flake.nix` gets no hint.

    Args:
        root: The root of the project.
        ref: The commit of the kit in `spezi.lock`.

    Returns:
        The hints.
    """
    text = _flake_text(root)
    needs_input = bool(text) and not _INPUT.search(text)
    needs_package = bool(text) and not re.search(r"\b(?:spezi|specs)\.packages", text)
    input_hint = f"hint: add to {_FLAKE}:\n{_INPUT_LINES.replace('{ref}', ref)}"
    package_hint = f"hint: add {_PACKAGE} to the packages of your devShell"
    return (
        *((input_hint,) if needs_input else ()),
        *((package_hint,) if needs_package else ()),
    )


def update_hint(root: Path, ref: str) -> tuple[str, ...]:
    """Return the hint to set the input of the kit to its commit, or none (spec 000300).

    Args:
        root: The root of the project.
        ref: The commit of the kit in `spezi.lock` after the update.

    Returns:
        The hint when the input `spezi` of `flake.nix` names a different commit.
    """
    match _INPUT.search(_flake_text(root)):
        case None:
            return ()
        case found if found.group(0) == f'"github:frederikbeimgraben/spezi/{ref}"':
            return ()
        case _:
            return (
                f"hint: set the ref of the input spezi in {_FLAKE} to {ref}"
                " and run nix flake update spezi",
            )
