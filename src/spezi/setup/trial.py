"""Run `update` and `add` first in a temporary copy of the project (spec 000349).

The copy holds each file that git does not ignore, and the folders of the editor extensions.
Its git folder shares the objects of the project. After `Run?`, the changes of the copy go into
the project.
"""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
from collections.abc import Generator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from spezi.changes import Mark, copy_file, delete_file
from spezi.errors import SpeziError
from spezi.setup.ide import FOLDERS
from spezi.setup.kit import KitError, run_command

type Change = tuple[Mark, str]
type _Saved = tuple[str, bytes | str | None, int | None]


class _WriteError(SpeziError):
    """A change of the trial run could not go into the project (spec 000358)."""


def _git(root: Path, *args: str) -> str | None:
    """Run git in a folder.

    Args:
        root: The folder.
        *args: The arguments of git.

    Returns:
        The output, or None when git fails or the folder is not in a work tree.
    """
    try:
        return run_command("git", *args, cwd=root)
    except KitError:
        return None


def _all_files(root: Path) -> tuple[str, ...]:
    """Return each file below a folder outside `.git`, as a path from the folder.

    Args:
        root: The folder.

    Returns:
        The paths, sorted.
    """
    return tuple(
        sorted(
            p.relative_to(root).as_posix()
            for p in root.rglob("*")
            if (p.is_file() or p.is_symlink()) and ".git" not in p.relative_to(root).parts
        )
    )


def _behind_links(root: Path, names: tuple[str, ...]) -> tuple[str, ...]:
    """Replace each link to a folder with the files behind it (spec 000357).

    Args:
        root: The root of the project.
        names: The paths from the root.

    Returns:
        The paths, with the files below each linked folder in place of the link.
    """
    linked = frozenset(n for n in names if (root / n).is_symlink() and (root / n).is_dir())
    inside = {
        name: tuple(f"{name}/{inner}" for inner in _all_files(root / name)) for name in linked
    }
    return tuple(rel for name in names for rel in inside.get(name, (name,)))


def _project_files(root: Path, top: Path | None) -> tuple[str, ...]:
    """Return the files of the trial copy, as paths from the root of the project.

    Args:
        root: The root of the project.
        top: The top folder of the git work tree, or None without git.

    Returns:
        The files that git does not ignore and the files of the editor folders, sorted.
    """
    tracked = _git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", ".") or ""
    names = tuple(n for n in tracked.split("\0") if n) if top is not None else _all_files(root)
    listed = _behind_links(root, names)
    editors = tuple(
        f"{rel}/{name}"
        for rel in FOLDERS.values()
        if (root / rel).is_dir()
        for name in _all_files(root / rel)
    )
    return tuple(sorted({*listed, *editors}))


def _copy_one(source: Path, target: Path) -> None:
    """Copy one file, with its folders: the content behind a link, or a link without a target.

    The copy of a file gets the write permission of the owner, so that the trial run can change it.

    Args:
        source: The file.
        target: The new file.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    match source.is_file(), source.is_symlink():
        case True, _:
            shutil.copy2(source, target)
            target.chmod(stat.S_IMODE(target.stat().st_mode) | stat.S_IWUSR)
        case False, True:
            target.symlink_to(os.readlink(source))
        case _:
            pass


def _git_path(root: Path, name: str) -> Path | None:
    """Return the absolute path of a file of the git folder of a project.

    Args:
        root: The root of the project.
        name: The name below the git folder, or `--git-common-dir` for the shared folder.

    Returns:
        The path, or None when git fails.
    """
    args = ("--git-common-dir",) if name == "--git-common-dir" else ("--git-path", name)
    found = _git(root, "rev-parse", "--path-format=absolute", *args)
    return Path(found.strip()) if found else None


def _share_git(root: Path, copy: Path) -> None:
    """Give the copy a git folder with the index, the config and the objects of the project.

    Args:
        root: The root of the project.
        copy: The top folder of the copy.
    """
    run_command("git", "init", "-q", str(copy))
    common = _git_path(root, "--git-common-dir")
    if common is not None:
        (copy / ".git" / "objects" / "info" / "alternates").write_text(
            f"{common / 'objects'}\n", encoding="utf-8"
        )
    for name in ("index", "config", "info/exclude"):
        found = _git_path(root, name)
        if found is not None and found.is_file():
            _copy_one(found, copy / ".git" / name)


@dataclass(frozen=True, slots=True)
class Trial:
    """The temporary copy of a project.

    Attributes:
        root: The root of the project in the copy.
        files: The files that the copy got from the project, as paths from the root.
    """

    root: Path
    files: tuple[str, ...]


@contextmanager
def trial_copy(root: Path) -> Generator[Trial]:
    """Make a temporary copy of a project for the trial run, and remove it after the block.

    Args:
        root: The root of the project.

    Yields:
        The copy.
    """
    found = _git(root, "rev-parse", "--show-toplevel")
    top = Path(found.strip()).resolve() if found else None
    base = top or root.resolve()
    inner = root.resolve().relative_to(base)
    files = _project_files(root, top)
    with tempfile.TemporaryDirectory(prefix="spezi-trial-") as tmp:
        copy = Path(tmp) / "project"
        copy.mkdir()
        if top is not None:
            _share_git(root, copy)
        for rel in files:
            _copy_one(root / rel, copy / inner / rel)
        yield Trial(copy / inner, files)


def _bytes(path: Path) -> bytes | None:
    """Return the content of a file, also behind a link, or the target of a link without a file.

    Args:
        path: The file.

    Returns:
        The bytes or None.
    """
    match path.is_file(), path.is_symlink():
        case True, _:
            return path.read_bytes()
        case False, True:
            return b"link:" + os.readlink(path).encode()
        case _:
            return None


def _mark(old: bytes | None, new: bytes | None) -> Mark | None:
    """Return the mark of the change of one file.

    Args:
        old: The content in the project, or None.
        new: The content in the copy, or None.

    Returns:
        The mark, or None when the file did not change.
    """
    match old, new:
        case None, None:
            return None
        case None, _:
            return Mark.ADDED
        case _, None:
            return Mark.DELETED
        case _ if old != new:
            return Mark.MODIFIED
        case _:
            return None


def differences(root: Path, trial: Trial) -> tuple[Change, ...]:
    """Return each file that the trial run added, changed or removed.

    A file of the project that the copy did not get, for example a file that git ignores, stays
    as it is (spec 000367).

    Args:
        root: The root of the project.
        trial: The copy after the trial run.

    Returns:
        The mark and the path of each change, sorted by path.
    """
    marks = (
        (_mark(_bytes(root / rel), _bytes(trial.root / rel)), rel)
        for rel in sorted({*trial.files, *_all_files(trial.root)})
        if rel in trial.files or _bytes(root / rel) is None
    )
    return tuple((mark, rel) for mark, rel in marks if mark is not None)


def _save(root: Path, rel: str) -> _Saved:
    """Return the old state of a file of the project: its bytes, the target of a link, or None.

    Args:
        root: The root of the project.
        rel: The path from the root.

    Returns:
        The path, the bytes or the link target or None, and the mode of a file.
    """
    path = root / rel
    match path.is_symlink(), path.is_file():
        case True, _:
            return (rel, os.readlink(path), None)
        case False, True:
            return (rel, path.read_bytes(), path.stat().st_mode)
        case _:
            return (rel, None, None)


def _restore(root: Path, saved: tuple[_Saved, ...]) -> None:
    """Give each file its old state again, without a record of the change.

    Args:
        root: The root of the project.
        saved: The old state of each file.
    """
    for rel, old, mode in saved:
        path = root / rel
        if path.is_symlink():
            path.unlink()
        match old:
            case None:
                path.unlink(missing_ok=True)
                _prune(root, path.parent)
            case str():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(old)
            case bytes():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(old)
                if mode is not None:
                    path.chmod(mode)


def _apply_one(root: Path, trial: Trial, mark: Mark, rel: str) -> None:
    """Write one change of the trial run into the project.

    Args:
        root: The root of the project.
        trial: The copy after the trial run.
        mark: The mark of the change.
        rel: The path from the root.
    """
    _owner_writes(root, root / rel)
    match mark:
        case Mark.DELETED:
            delete_file(root / rel)
            _prune(root, (root / rel).parent)
        case _:
            copy_file(trial.root / rel, root / rel)


def _owner_writes(root: Path, path: Path) -> None:
    """Give a file and each folder above it in the project the write permission of the owner.

    Spec 000349. Old versions of the kit wrote some folders and files without it.

    Args:
        root: The root of the project.
        path: The file.
    """
    for found in (path, *path.parents):
        if found.is_relative_to(root) and found.exists() and not found.is_symlink():
            mode = found.stat().st_mode
            if not mode & stat.S_IWUSR:
                found.chmod(stat.S_IMODE(mode) | stat.S_IWUSR)


def apply(root: Path, trial: Trial, changes: tuple[Change, ...]) -> None:
    """Write the changes of the trial run into the project, and record each change.

    On a write error, give each file its old state again (spec 000358).

    Args:
        root: The root of the project.
        trial: The copy after the trial run.
        changes: The changes.

    Raises:
        _WriteError: When a change cannot go into the project.
    """
    saved = tuple(_save(root, rel) for _, rel in changes)
    for done, (mark, rel) in enumerate(changes, 1):
        try:
            _apply_one(root, trial, mark, rel)
        except OSError as error:
            _restore(root, saved[: done - 1])
            with suppress(OSError):
                _restore(root, saved[done - 1 : done])
            raise _WriteError(f"{rel}: {error.strerror or error}; no file changed") from error


def _prune(root: Path, folder: Path) -> None:
    """Remove a folder and each folder above it below the root while it is empty.

    Args:
        root: The root of the project.
        folder: The first folder.
    """
    for path in (folder, *folder.parents):
        if (
            path == root
            or not path.is_relative_to(root)
            or not path.is_dir()
            or any(path.iterdir())
        ):
            return
        path.rmdir()
