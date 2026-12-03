"""The known repositories in the folder `repositories/` of the kit (spec 000381)."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from spezi.errors import SpeziError
from spezi.specs.project import REPO

FOLDER = "repositories"
"""The folder of the kit with one TOML file for each known repository."""

OTHER_REPO = "other repository"
"""The last choice of `spezi add` without a repository (spec 000317)."""


class KnownError(SpeziError):
    """A file of `repositories/` is not valid."""


class NoRepoError(SpeziError):
    """`spezi add` has no repository and no terminal (spec 000317)."""


@dataclass(frozen=True, slots=True)
class Known:
    """One known repository.

    Attributes:
        repo: The full name of the repository.
        description: What the rules of the repository are for.
        include: The folders to copy.
    """

    repo: str
    description: str
    include: tuple[str, ...]

    @property
    def label(self) -> str:
        """Return the text of the repository in a question."""
        return f"{self.repo} - {self.description}"


def _known(path: Path) -> Known:
    """Read one file of `repositories/`.

    Args:
        path: The file.

    Returns:
        The repository.

    Raises:
        KnownError: The file is no valid TOML or has a bad key.
    """
    name = f"{FOLDER}/{path.name}"
    try:
        data: Mapping[str, object] = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise KnownError(f"{name}: no valid TOML: {error}") from error
    repo, description, include = (data.get(k) for k in ("repo", "description", "include"))
    folders = cast("list[object]", include) if isinstance(include, list) else [None]
    match repo, description:
        case str(), str() if re.fullmatch(REPO, repo) and all(isinstance(f, str) for f in folders):
            return Known(repo, description, tuple(str(f) for f in folders))
        case _:
            raise KnownError(
                f'{name}: needs repo = "<host>/<group>/.../<repo>", description = "..."'
                ' and include = ["<folder>/"]'
            )


def read_known(root: Path) -> tuple[Known, ...]:
    """Read the known repositories of a checkout of the kit, sorted by name.

    Args:
        root: The root of the checkout.

    Returns:
        The repositories, or none without the folder.
    """
    return tuple(sorted((_known(p) for p in (root / FOLDER).glob("*.toml")), key=lambda k: k.repo))


def no_repo_text(known: tuple[Known, ...]) -> str:
    """Return the error of `spezi add` without a repository and without a terminal.

    Args:
        known: The known repositories.

    Returns:
        The line that asks for a repository, and one line for each known repository.
    """
    return "\n".join(
        (
            "give a repository: spezi add <repo> [<ref>]; the known repositories:",
            *(f"  {k.repo}: {k.description}" for k in known),
        )
    )
