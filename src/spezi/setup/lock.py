"""The file `spezi.lock`: the commit, the folders and the hash of each copy (spec 000082).

`spezi.toml` names a tag, a branch or a commit as `ref`. `spezi.lock` holds the commit that
`ref` named at the last `spezi update` or `spezi add`, and the hash of the copy below
`specs/.upstream/`. `spezi install` loads a copy again only when it does not agree with
`spezi.lock`, and `spezi check` finds a copy that a person changed.
"""

from __future__ import annotations

import base64
import hashlib
import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from spezi.changes import write_text

LOCK_NAME = "spezi.lock"
OLD_LOCK_NAME = "specs.lock"
HEAD = (
    "# Written by spezi init, install, update, add, remove and configure (000082). Do not edit.\n"
)


@dataclass(frozen=True, slots=True)
class Locked:
    """The entry of one repository in `spezi.lock`.

    Attributes:
        ref: The `ref` of `spezi.toml` that gave the commit; empty for a transitive upstream.
        commit: The commit of the copy.
        include: The folders of the copy below `specs/`, without slashes; empty for all.
        hash: The hash of the copy (`tree_hash`).
        via: The direct upstreams that bring a transitive upstream, sorted; empty for a direct
            upstream (spec 000092).
    """

    ref: str
    commit: str
    include: tuple[str, ...]
    hash: str
    via: tuple[str, ...] = ()


def tree_hash(folder: Path) -> str:
    """Return the SHA-256 hash of the paths and the contents of the files below a folder.

    Each file adds its path relative to `folder`, a null byte, the length of its content, a null
    byte and its content, in the order of the sorted paths.

    Args:
        folder: The folder.

    Returns:
        `sha256-<base64>`. A missing folder gives the hash of no files.
    """
    files = sorted(
        (p.relative_to(folder).as_posix(), p)
        for p in (folder.rglob("*") if folder.is_dir() else ())
        if p.is_file()
    )
    data = b"".join(_hashed(rel, path.read_bytes()) for rel, path in files)
    return f"sha256-{base64.b64encode(hashlib.sha256(data).digest()).decode()}"


def _hashed(rel: str, content: bytes) -> bytes:
    """Return the bytes of one file for the hash of a folder.

    Args:
        rel: The path of the file, relative to the folder.
        content: The content of the file.

    Returns:
        The path, a zero byte, the length, a zero byte and the content.
    """
    return f"{rel}\0{len(content)}\0".encode() + content


def _texts(value: object) -> tuple[str, ...] | None:
    """Return a list of texts as a tuple.

    Args:
        value: The value of a key.

    Returns:
        The texts, or None when the value is no list of texts.
    """
    items = cast("list[object]", value) if isinstance(value, list) else [None]
    return (
        tuple(i for i in items if isinstance(i, str))
        if all(isinstance(i, str) for i in items)
        else None
    )


def _entry(table: Mapping[str, object]) -> Locked | None:
    """Return one entry of `spezi.lock`, or None when a key is missing or has a wrong type.

    Args:
        table: The table of the repository.

    Returns:
        The entry or None.
    """
    match (
        table.get("ref", ""),
        table.get("commit"),
        _texts(table.get("include", [])),
        table.get("hash"),
        _texts(table.get("via", [])),
    ):
        case str() as ref, str() as commit, tuple() as include, str() as digest, tuple() as via if (
            bool(ref) != bool(via)
        ):
            return Locked(
                ref,
                commit,
                tuple(f.strip("/") for f in include),
                digest,
                tuple(sorted(via)),
            )
        case _:
            return None


def _lock_path(root: Path) -> Path:
    """Return `spezi.lock`, or `specs.lock` before the migration of the name.

    Args:
        root: The root of the project.

    Returns:
        The file that exists, else `spezi.lock`.
    """
    return next(
        (root / n for n in (LOCK_NAME, OLD_LOCK_NAME) if (root / n).is_file()), root / LOCK_NAME
    )


def lock_error(root: Path) -> str | None:
    """Return the TOML error of `spezi.lock`, or None for a valid or a missing file (spec 000082).

    Args:
        root: The root of the project.

    Returns:
        The error, or None.
    """
    path = _lock_path(root)
    try:
        if path.is_file():
            tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        return str(error)
    return None


def read_lock(root: Path) -> Mapping[str, Locked]:
    """Read `spezi.lock`. A missing or broken file or entry gives no entry.

    Before the migration of the name, the file is `specs.lock`.

    Args:
        root: The root of the project.

    Returns:
        The entry of each repository.
    """
    path = _lock_path(root)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except tomllib.TOMLDecodeError:
        return {}
    tables = data.get("upstream", {})
    found = (
        {
            repo: _entry(cast("Mapping[str, object]", table))
            for repo, table in cast("Mapping[str, object]", tables).items()
            if isinstance(table, dict)
        }
        if isinstance(tables, dict)
        else {}
    )
    return {repo: entry for repo, entry in found.items() if entry is not None}


def _quoted(text: str) -> str:
    """Return a text as a TOML basic string, with each quote and backslash escaped.

    Args:
        text: The text.

    Returns:
        The string in double quotes.
    """
    return json.dumps(text, ensure_ascii=False)


def lock_text(entries: Mapping[str, Locked]) -> str:
    """Return the text of `spezi.lock`, valid TOML for each name and ref (spec 000082).

    Args:
        entries: The entry of each repository.

    Returns:
        The text, with the repositories sorted.
    """
    return HEAD + "".join(_entry_text(repo, e) for repo, e in sorted(entries.items()))


def _entry_text(repo: str, entry: Locked) -> str:
    """Return the table of one repository in `spezi.lock`.

    Args:
        repo: The repository.
        entry: Its entry.

    Returns:
        The text of the table, with an empty line before it.
    """
    origin = (
        f"via = [{', '.join(_quoted(v) for v in entry.via)}]\n"
        if entry.via
        else f"ref = {_quoted(entry.ref)}\n"
    )
    include = f"include = [{', '.join(_quoted(f'{f}/') for f in entry.include)}]\n"
    commit = f"commit = {_quoted(entry.commit)}\n"
    return f"\n[upstream.{_quoted(repo)}]\n{origin}{commit}{include}hash = {_quoted(entry.hash)}\n"


def _write_lock(root: Path, entries: Mapping[str, Locked]) -> None:
    """Write `spezi.lock`.

    Args:
        root: The root of the project.
        entries: The entry of each repository.
    """
    write_text(root / LOCK_NAME, lock_text(entries))


def set_locked(root: Path, repo: str, entry: Locked) -> None:
    """Set the entry of one repository in `spezi.lock`. Keep the other entries.

    Args:
        root: The root of the project.
        repo: The repository.
        entry: The new entry.
    """
    _write_lock(root, {**read_lock(root), repo: entry})


def drop_locked(root: Path, repos: frozenset[str]) -> None:
    """Remove the entries of repositories that `spezi.toml` does not name any more.

    Args:
        root: The root of the project.
        repos: The repositories of `spezi.toml` and the transitive upstreams that stay.
    """
    current = read_lock(root)
    if set(current) - repos:
        _write_lock(root, {r: e for r, e in current.items() if r in repos})
