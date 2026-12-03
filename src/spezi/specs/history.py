"""Read a rule of the project at a ref from the local git (spec 000407, 000071)."""

from __future__ import annotations

import subprocess
from functools import cache
from pathlib import Path, PurePosixPath

from spezi.errors import SpeziError
from spezi.specs.project import parse_front_matter


def _git(root: Path, *args: str) -> str | None:
    """Run git in a folder and return its output, or None when it fails.

    Args:
        root: The folder.
        *args: The arguments of git.

    Returns:
        The output, or None.
    """
    try:
        return subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


@cache
def commit(root: Path, ref: str) -> str | None:
    """Return the commit of a ref in the local git, or None when git does not know the ref.

    Args:
        root: The root of the project.
        ref: A tag, a branch or a commit.

    Returns:
        The full commit, or None.
    """
    out = _git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}")
    return out.strip() or None if out is not None else None


@cache
def _files(root: Path, at: str) -> tuple[str, ...]:
    """Return the path of each file of a commit.

    Args:
        root: The root of the project.
        at: The commit.

    Returns:
        The paths below the root.
    """
    out = _git(root, "ls-tree", "-r", "-z", "--name-only", at)
    return tuple(p for p in (out or "").split("\0") if p)


def rule_path(root: Path, specs: str, at: str, number: str) -> str | None:
    """Return the path of the spec file of a rule of the project in a commit.

    Args:
        root: The root of the project.
        specs: The folder of the specs below the root, for example `specs`.
        at: The commit.
        number: The number of the rule.

    Returns:
        The path below the root, or None when the commit has no spec file with this number.
    """
    return next(
        (
            p
            for p in _files(root, at)
            if PurePosixPath(p).is_relative_to(specs)
            and not PurePosixPath(p).is_relative_to(f"{specs}/.upstream")
            and PurePosixPath(p).name.startswith(f"{number}_")
            and p.endswith(".md")
        ),
        None,
    )


def text_at(root: Path, at: str, path: str) -> str | None:
    """Return the text of a file in a commit.

    Args:
        root: The root of the project.
        at: The commit.
        path: The path below the root.

    Returns:
        The text, or None.
    """
    return _git(root, "show", f"{at}:{path}")


def status_at(root: Path, specs: str, at: str, number: str) -> str | None:
    """Return the status of a rule of the project in a commit.

    Args:
        root: The root of the project.
        specs: The folder of the specs below the root.
        at: The commit.
        number: The number of the rule.

    Returns:
        The status as text, an empty text for a file without a valid status, or None when the
        commit has no spec file with this number.
    """
    path = rule_path(root, specs, at, number)
    text = text_at(root, at, path) if path else None
    try:
        parsed = parse_front_matter(text) if text is not None else None
    except SpeziError:
        parsed = None
    status = parsed[0].get("status") if parsed else None
    return None if path is None else status if isinstance(status, str) else ""
