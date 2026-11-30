"""Record the files that a command creates, changes or deletes (spec 000077).

Each place that writes a file reports it here. A command that runs in `recording()` gets the
list at its end. A write with the same content is no change.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from enum import StrEnum
from pathlib import Path

MIGRATED = "migrated: "
"""The start of the hint line of a migration that ran (spec 000081)."""

REPO_LINE = re.compile(
    r"(updated \S+ to |installed \S+ at |\S+ is up to date at )[0-9a-f]+( via \S+(, \S+)*)?"
)
"""The line of one repository that a command loaded or checked (spec 000067, 000083)."""


def repos_first(hints: tuple[str, ...]) -> tuple[str, ...]:
    """Return the hints with the lines of the repositories first, each group in its order.

    Args:
        hints: The hints.

    Returns:
        The same hints in the new order.
    """
    return (
        *(h for h in hints if REPO_LINE.fullmatch(h)),
        *(h for h in hints if not REPO_LINE.fullmatch(h)),
    )


class Mark(StrEnum):
    """The mark of a change, as in `git status --short`."""

    ADDED = "A"
    MODIFIED = "M"
    DELETED = "D"


_LOG: ContextVar[dict[Path, Mark] | None] = ContextVar("changes", default=None)
_START: ContextVar[dict[Path, bytes | None] | None] = ContextVar("start", default=None)
_TOUCHED: ContextVar[dict[str, set[Path]] | None] = ContextVar("touched", default=None)
_STEPS: ContextVar[tuple[str, ...]] = ContextVar("steps", default=())


@contextmanager
def recording() -> Generator[Mapping[Path, Mark]]:
    """Record the changes of the code in the block.

    Yields:
        The changes by absolute path. The mapping fills while the block runs.
    """
    log: dict[Path, Mark] = {}
    token = _LOG.set(log)
    start = _START.set({})
    touched = _TOUCHED.set({})
    try:
        yield log
    finally:
        _TOUCHED.reset(touched)
        _START.reset(start)
        _LOG.reset(token)


@contextmanager
def touching(step: str) -> Generator[None]:
    """Note each file that the block writes as a file of one step, for example a migration.

    Args:
        step: The name of the step.

    Yields:
        Nothing.
    """
    notes = _TOUCHED.get()
    if notes is not None:
        notes.setdefault(step, set())
    token = _STEPS.set((*_STEPS.get(), step))
    try:
        yield
    finally:
        _STEPS.reset(token)


def quiet_migrations(hints: tuple[str, ...], changed: Callable[[Path], bool]) -> tuple[str, ...]:
    """Remove each line `migrated: <description>` whose migration changed no file in the end.

    Spec 000282. Call it in the block of `recording()` that ran the migrations.

    Args:
        hints: The hints of the command.
        changed: Returns True for a file that the command changed in the end.

    Returns:
        The hints without the lines of the migrations that changed no file.
    """
    notes = _TOUCHED.get() or {}
    return tuple(
        h
        for h in hints
        if not h.startswith(MIGRATED)
        or (paths := notes.get(h.removeprefix(MIGRATED))) is None
        or any(changed(p) for p in paths)
    )


type _Undo = Callable[[], None]

_UNDO: ContextVar[list[_Undo] | None] = ContextVar("undo", default=None)


@contextmanager
def undoing() -> Generator[None]:
    """Give each file and folder that the block changed its old state again on an error.

    Spec 000362. The block raises its error again after the restore. A step of the restore that
    fails, for example for the file whose write failed, does not stop the other steps.

    Yields:
        Nothing.
    """
    steps: list[_Undo] = []
    token = _UNDO.set(steps)
    try:
        yield
    except BaseException:
        for step in reversed(steps):
            with suppress(OSError):
                step()
        raise
    finally:
        _UNDO.reset(token)


def _missing(path: Path) -> tuple[Path, ...]:
    """Return the folders above a path that do not exist, the deepest first.

    Args:
        path: The file or the folder.

    Returns:
        The folders.
    """
    return tuple(p for p in path.parents if not p.exists())


def _drop_folders(folders: tuple[Path, ...]) -> None:
    """Delete each folder of a list that is empty, in the order of the list.

    Args:
        folders: The folders, the deepest first.
    """
    for folder in folders:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def _keep_file(path: Path, old: bytes | None) -> None:
    """Note the old state of a file before a write, when a block runs in `undoing()`.

    Args:
        path: The file.
        old: The old bytes, or None when the file is not there.
    """
    steps = _UNDO.get()
    if steps is None:
        return
    created = _missing(path)

    def undo() -> None:
        """Give the file its old bytes again, or delete it and the folders of the write."""
        match old:
            case None:
                path.unlink(missing_ok=True)
            case bytes():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(old)
        _drop_folders(created)

    steps.append(undo)


def _keep_tree(folder: Path, old: Mapping[Path, bytes]) -> None:
    """Note the old files of a folder before a write, when a block runs in `undoing()`.

    Args:
        folder: The folder.
        old: The bytes of each old file, by relative path.
    """
    steps = _UNDO.get()
    if steps is None:
        return
    created = (folder, *_missing(folder)) if not folder.exists() else ()

    def undo() -> None:
        """Give the folder its old files again, or delete it and the folders of the write."""
        _rmtree(folder)
        for rel, data in old.items():
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / rel).write_bytes(data)
        _drop_folders(created)

    steps.append(undo)


def _merge(before: Mark | None, after: Mark) -> Mark | None:
    """Return the mark of two changes of one file in sequence.

    Args:
        before: The first mark, or None.
        after: The second mark.

    Returns:
        The total mark, or None when the file is as before.
    """
    match (before, after):
        case (Mark.ADDED, Mark.MODIFIED):
            return Mark.ADDED
        case (Mark.ADDED, Mark.DELETED):
            return None
        case (Mark.DELETED, Mark.ADDED):
            return Mark.MODIFIED
        case _:
            return after


def _note(path: Path, mark: Mark) -> None:
    """Record one change.

    Args:
        path: The file.
        mark: The change.
    """
    log = _LOG.get()
    if log is None:
        return
    key = path.resolve()
    match _merge(log.get(key), mark):
        case None:
            log.pop(key, None)
        case total:
            log[key] = total


def _content(path: Path) -> bytes | None:
    """Return the bytes of a file, or None without a file.

    Args:
        path: The file.

    Returns:
        The bytes or None.
    """
    return path.read_bytes() if path.is_file() else None


def _compare(path: Path, old: bytes | None) -> None:
    """Record the change of a file from its old content.

    Args:
        path: The file.
        old: The old bytes, or None when the file was not there.
    """
    _compare_bytes(path, old, _content(path))


def with_endings(old: bytes | None, new: bytes) -> bytes:
    """Return the new bytes of a text file with the line endings of the old file (spec 000378).

    Args:
        old: The old bytes, or None without a file.
        new: The new bytes.

    Returns:
        The old bytes when the two texts differ only in the line endings, the new text with
        CRLF when the old text has CRLF, else the new bytes.
    """
    lf = new.replace(b"\r\n", b"\n")
    match old is not None and b"\r\n" in old and _text(old) and _text(new):
        case True if old is not None and old.replace(b"\r\n", b"\n") == lf:
            return old
        case True:
            return lf.replace(b"\n", b"\r\n")
        case _:
            return new


def _text(data: bytes) -> bool:
    """Return True for bytes that are UTF-8 text.

    Args:
        data: The bytes.

    Returns:
        True when the bytes decode as UTF-8.
    """
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _keep_endings(target: Path, old: Mapping[Path, bytes], new: Mapping[Path, bytes]) -> None:
    """Give each copied file the line endings of the file that it replaces (spec 000378).

    Args:
        target: The folder of the copy.
        old: The old bytes by relative path.
        new: The new bytes by relative path.
    """
    for rel, data in new.items():
        fixed = with_endings(old.get(rel), data)
        if fixed != data:
            (target / rel).write_bytes(fixed)


def write_text(path: Path, text: str) -> None:
    """Write a text file, with its folders, and record the change.

    A file with the same content stays as it is (spec 000244).

    Args:
        path: The file.
        text: The new text.
    """
    old = _content(path)
    new = with_endings(old, text.encode("utf-8"))
    if new == old:
        return
    _keep_file(path, old)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(new)
    _compare(path, old)


@contextmanager
def watching(*paths: Path) -> Generator[None]:
    """Record the changes that a different program makes to some files.

    Args:
        *paths: The files.

    Yields:
        Nothing.
    """
    old = {p: _content(p) for p in paths}
    for path, before in old.items():
        _keep_file(path, before)
    yield
    for path, before in old.items():
        _compare(path, before)


def _files(root: Path) -> Mapping[Path, bytes]:
    """Return the bytes of each file below a folder, by relative path.

    Args:
        root: The folder.

    Returns:
        The bytes by relative path.
    """
    return (
        {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        if root.is_dir()
        else {}
    )


def _unlock(folder: Path) -> None:
    """Give the owner write access to a folder and to all its files and folders.

    A copy from the Nix store is read-only, so that a later move or delete would fail.

    Args:
        folder: The folder. Nothing happens when it does not exist.
    """
    for path in (
        p for p in ((folder, *folder.rglob("*")) if folder.is_dir() else ()) if not p.is_symlink()
    ):
        path.chmod(path.stat().st_mode | stat.S_IWUSR)


def _rmtree(folder: Path) -> None:
    """Delete a folder with its read-only parts, when it exists.

    Args:
        folder: The folder.
    """
    _unlock(folder)
    shutil.rmtree(folder, ignore_errors=True)


def _ignore(source: Path, left_out: frozenset[str]) -> Callable[[str, list[str]], set[str]]:
    """Return the names that a copy of a `specs/` folder leaves out (spec 000048).

    Args:
        source: The folder to copy.
        left_out: The folders below `source` to leave out, without slashes at the ends.

    Returns:
        The function for `shutil.copytree`: each hidden name, `upstream` at the top, and each
        folder of `left_out`.
    """
    top = str(source)
    return lambda folder, names: {
        n
        for n in names
        if n.startswith(".")
        or (folder == top and n == "upstream")
        or (Path(folder) / n).relative_to(source).as_posix() in left_out
    }


def replace_tree(
    source: Path,
    target: Path,
    folders: Iterable[str] = (),
    left_out: Iterable[str] = (),
    files: Iterable[tuple[str, Path]] = (),
) -> None:
    """Replace the folder `target` with a copy of `source`, and record each changed file.

    Without `folders`, the copy holds all of `source` except each hidden file or folder, for
    example `.upstream/` and `.templates/`, and the folder `upstream/` at the top of `source`,
    where the copies of a kit before `.upstream/` were (spec 000048).

    Args:
        source: The folder to copy.
        target: The folder to replace.
        folders: The folders of `source` to copy, or empty for all of `source`.
        left_out: The folders below `source` that the copy leaves out, also inside `folders`.
        files: More files of the copy, each as its name below `target` and its source file.
    """
    skip = frozenset(f.strip("/") for f in left_out)
    old = _files(target)
    _keep_tree(target, old)
    _rmtree(target)
    match tuple(folders):
        case ():
            shutil.copytree(source, target, ignore=_ignore(source, skip))
        case chosen:
            for folder in chosen:
                shutil.copytree(
                    source / folder,
                    target / folder,
                    ignore=lambda at, names: {
                        n for n in names if (Path(at) / n).relative_to(source).as_posix() in skip
                    },
                )
    for name, path in files:
        shutil.copyfile(path, target / name)
    _unlock(target)
    _keep_endings(target, old, _files(target))
    new = _files(target)
    for rel in sorted({*old, *new}):
        _compare_bytes(target / rel, old.get(rel), new.get(rel))


def copy_file(source: Path, target: Path) -> None:
    """Copy a file or a link over a file, with its folders, and record the change.

    A file goes through a link to a file at the target (spec 000357).

    Args:
        source: The file to copy.
        target: The file to replace.
    """
    old = _content(target)
    _keep_file(target, old)
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink() or (target.is_symlink() and not target.is_file()):
        target.unlink(missing_ok=True)
    match source.is_symlink():
        case True:
            target.symlink_to(os.readlink(source))
        case False:
            shutil.copy2(source, target)
            target.write_bytes(with_endings(old, target.read_bytes()))
    _compare_bytes(target, old, _content(target))


def delete_file(path: Path) -> None:
    """Delete a file when it exists, and record the change.

    Args:
        path: The file.
    """
    old = _content(path)
    _keep_file(path, old)
    path.unlink(missing_ok=True)
    _compare_bytes(path, old, None)


def move_tree(source: Path, target: Path) -> None:
    """Move a folder to a new place that replaces any folder there, and record each change.

    Args:
        source: The folder to move. Nothing happens when it does not exist.
        target: The new place.
    """
    if not source.is_dir():
        return
    old = _files(source)
    _keep_tree(source, old)
    replace_tree_all(source, target)
    _unlock(source)
    shutil.rmtree(source)
    for rel in sorted(old):
        _compare_bytes(source / rel, old[rel], None)


def replace_tree_all(source: Path, target: Path) -> None:
    """Replace the folder `target` with a full copy of `source`, and record each changed file.

    Args:
        source: The folder to copy.
        target: The folder to replace.
    """
    old = _files(target)
    _keep_tree(target, old)
    _rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    _unlock(target)
    _keep_endings(target, old, _files(target))
    new = _files(target)
    for rel in sorted({*old, *new}):
        _compare_bytes(target / rel, old.get(rel), new.get(rel))


def _compare_bytes(path: Path, old: bytes | None, new: bytes | None) -> None:
    """Record the change of a file from its old and its new bytes.

    A file that has its content from the start of the recording again is no change
    (spec 000077, 000244).

    Args:
        path: The file.
        old: The old bytes, or None.
        new: The new bytes, or None.
    """
    notes = _TOUCHED.get()
    if notes is not None:
        for step in _STEPS.get():
            notes.setdefault(step, set()).add(path.resolve())
    start = _START.get()
    first = old if start is None else start.setdefault(path.resolve(), old)
    log = _LOG.get()
    if first == new and log is not None:
        log.pop(path.resolve(), None)
        return
    match (old, new):
        case (None, None):
            return
        case (None, _):
            _note(path, Mark.ADDED)
        case (_, None):
            _note(path, Mark.DELETED)
        case (before, after) if before != after:
            _note(path, Mark.MODIFIED)
        case _:
            return


def lines(log: Mapping[Path, Mark], root: Path) -> tuple[tuple[Mark, str], ...]:
    """Return the changes sorted by path, with paths relative to the root of the project.

    Args:
        log: The changes by absolute path.
        root: The root of the project.

    Returns:
        The mark and the path of each change.
    """
    base = root.resolve()
    return tuple(
        (mark, path.relative_to(base).as_posix() if path.is_relative_to(base) else str(path))
        for path, mark in sorted(log.items())
    )


def remove_tree(folder: Path) -> None:
    """Delete a folder when it exists, and record each deleted file.

    Args:
        folder: The folder.
    """
    old = _files(folder)
    _keep_tree(folder, old)
    _rmtree(folder)
    for rel in sorted(old):
        _compare_bytes(folder / rel, old[rel], None)
