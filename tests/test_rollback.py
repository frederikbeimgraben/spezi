"""Tests of the restore after an error of update and add (spec 000358), init and remove."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from conftest import RULES_REPO, Kit

from spezi.changes import delete_file, replace_tree_all, undoing, write_text
from spezi.errors import SpeziError
from spezi.setup import trial as trial_module
from spezi.setup.trial import apply, differences, trial_copy


def test_a_write_error_restores_each_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed write gives each changed file its old content, and the error names the file."""
    for name in ("a.md", "b.md", "c.md"):
        (tmp_path / name).write_text("old\n", encoding="utf-8")
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    subprocess.run(("git", "add", "-A"), cwd=tmp_path, check=True)
    real = trial_module.copy_file

    def failing(source: Path, target: Path) -> None:
        """Copy a file, but fail for `c.md`.

        Args:
            source: The file to copy.
            target: The file to replace.

        Raises:
            PermissionError: For `c.md`.
        """
        if target.name == "c.md":
            raise PermissionError(1, "Operation not permitted")
        real(source, target)

    monkeypatch.setattr(trial_module, "copy_file", failing)
    with trial_copy(tmp_path) as trial:
        (trial.root / "a.md").write_text("new\n", encoding="utf-8")
        (trial.root / "b.md").unlink()
        (trial.root / "c.md").write_text("new\n", encoding="utf-8")
        (trial.root / "d.md").write_text("new\n", encoding="utf-8")
        changes = differences(tmp_path, trial)
        with pytest.raises(SpeziError, match=r"^c\.md: Operation not permitted; no file changed$"):
            apply(tmp_path, trial, changes)
    assert {p.name: p.read_text(encoding="utf-8") for p in tmp_path.glob("*.md")} == {
        "a.md": "old\n",
        "b.md": "old\n",
        "c.md": "old\n",
    }


def test_a_file_that_cannot_be_written_keeps_the_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that the restore cannot write either does not hide the first error (spec 000358)."""
    for name in ("a.md", "b.md"):
        (tmp_path / name).write_text("old\n", encoding="utf-8")
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    subprocess.run(("git", "add", "-A"), cwd=tmp_path, check=True)
    real_copy = trial_module.copy_file
    real_write = Path.write_bytes

    def failing_copy(source: Path, target: Path) -> None:
        """Copy a file, but fail for `b.md`.

        Args:
            source: The file to copy.
            target: The file to replace.

        Raises:
            PermissionError: For `b.md`.
        """
        if target.name == "b.md":
            raise PermissionError(1, "Operation not permitted")
        real_copy(source, target)

    def failing_write(path: Path, data: bytes) -> int:
        """Write bytes, but fail for `b.md`.

        Args:
            path: The file.
            data: The bytes.

        Returns:
            The number of bytes.

        Raises:
            PermissionError: For `b.md`.
        """
        if path.name == "b.md":
            raise PermissionError(1, "Operation not permitted", str(path))
        return real_write(path, data)

    monkeypatch.setattr(trial_module, "copy_file", failing_copy)
    monkeypatch.setattr(Path, "write_bytes", failing_write)
    with trial_copy(tmp_path) as trial:
        (trial.root / "a.md").write_text("new\n", encoding="utf-8")
        (trial.root / "b.md").write_text("new\n", encoding="utf-8")
        changes = differences(tmp_path, trial)
        with pytest.raises(SpeziError, match=r"^b\.md: Operation not permitted; no file changed$"):
            apply(tmp_path, trial, changes)
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "old\n"


def test_a_failed_init_restores_the_project(kit: Kit, empty: Path) -> None:
    """An error of init leaves the project as before (spec 000362, 000367)."""
    (empty / ".mcp.json").write_text("[]\n", encoding="utf-8")
    (empty / ".gitignore").write_text("build/\n", encoding="utf-8")
    before = {p.relative_to(empty) for p in empty.rglob("*") if ".git" not in p.parts}
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 1
    assert ".mcp.json" in result.err
    assert {p.relative_to(empty) for p in empty.rglob("*") if ".git" not in p.parts} == before
    assert (empty / ".gitignore").read_text(encoding="utf-8") == "build/\n"


def test_undoing_restores_files_and_folders(tmp_path: Path) -> None:
    """A block in undoing() restores the changed files and deletes the new files and folders."""
    (tmp_path / "old.md").write_text("old\n", encoding="utf-8")
    (tmp_path / "tree").mkdir()
    (tmp_path / "tree/a.md").write_text("a\n", encoding="utf-8")
    (tmp_path / "source").mkdir()
    (tmp_path / "source/b.md").write_text("b\n", encoding="utf-8")
    with pytest.raises(OSError, match="stop"), undoing():
        write_text(tmp_path / "old.md", "new\n")
        write_text(tmp_path / "new/deep/c.md", "c\n")
        replace_tree_all(tmp_path / "source", tmp_path / "tree")
        replace_tree_all(tmp_path / "source", tmp_path / "other/tree")
        delete_file(tmp_path / "source/b.md")
        raise OSError("stop")
    assert (tmp_path / "old.md").read_text(encoding="utf-8") == "old\n"
    assert not (tmp_path / "new").exists()
    assert not (tmp_path / "other").exists()
    assert sorted(p.name for p in (tmp_path / "tree").iterdir()) == ["a.md"]
    assert (tmp_path / "source/b.md").read_text(encoding="utf-8") == "b\n"


def test_a_failed_remove_restores_the_project(kit: Kit, project: Path) -> None:
    """An error after the removal leaves the project as before (spec 000364)."""
    assert kit.run(project, "add", RULES_REPO, "main", "--raw").code == 0
    (project / ".mcp.json").write_text("[]\n", encoding="utf-8")
    names = ("spezi.toml", "spezi.lock", "specs/README.md")
    before = {n: (project / n).read_text(encoding="utf-8") for n in names}
    result = kit.run(project, "remove", RULES_REPO, "--raw")
    assert result.code == 1
    assert result.err.strip().endswith("; no file changed"), result.err
    assert {n: (project / n).read_text(encoding="utf-8") for n in names} == before
    assert (project / "specs/.upstream" / RULES_REPO).is_dir()


def test_a_failed_configure_restores_the_project(kit: Kit, project: Path) -> None:
    """An error of spezi configure leaves the project as before (spec 000364)."""
    (project / ".mcp.json").write_text("[]\n", encoding="utf-8")
    names = ("spezi.toml", "spezi.lock", ".mcp.json")
    before = {n: (project / n).read_text(encoding="utf-8") for n in names}
    result = kit.run(project, "configure", "features.mcp", "false", "--raw")
    assert result.code == 1
    assert result.err.strip().endswith("; no file changed"), result.err
    assert {n: (project / n).read_text(encoding="utf-8") for n in names} == before


def test_apply_gives_the_owner_the_write_permission(tmp_path: Path) -> None:
    """A folder and a file without the write permission of the owner get it (spec 000349)."""
    folder = tmp_path / "skills"
    folder.mkdir()
    (folder / "a.md").write_text("old\n", encoding="utf-8")
    (folder / "b.md").write_text("old\n", encoding="utf-8")
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    subprocess.run(("git", "add", "-A"), cwd=tmp_path, check=True)
    (folder / "a.md").chmod(0o444)
    folder.chmod(0o555)
    with trial_copy(tmp_path) as trial:
        (trial.root / "skills" / "a.md").write_text("new\n", encoding="utf-8")
        (trial.root / "skills" / "b.md").unlink()
        apply(tmp_path, trial, differences(tmp_path, trial))
    assert folder.stat().st_mode & 0o200
    assert (folder / "a.md").read_text(encoding="utf-8") == "new\n"
    assert not (folder / "b.md").exists()


def test_a_failed_index_after_remove_restores_the_project(kit: Kit, project: Path) -> None:
    """An error at the index after the removal leaves the project as before (spec 000364)."""
    assert kit.run(project, "add", RULES_REPO, "main", "--raw").code == 0
    names = ("spezi.toml", "spezi.lock")
    before = {n: (project / n).read_text(encoding="utf-8") for n in names}
    (project / "specs/README.md").unlink()
    (project / "specs/README.md").mkdir()
    result = kit.run(project, "remove", RULES_REPO, "--raw")
    assert result.code == 1
    assert result.err.strip().endswith("; no file changed"), result.err
    assert {n: (project / n).read_text(encoding="utf-8") for n in names} == before
    assert (project / "specs/.upstream" / RULES_REPO).is_dir()
