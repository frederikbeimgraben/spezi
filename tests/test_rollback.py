"""Tests of the restore after a write error of `spezi update` and `spezi add` (spec 000358)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from spezi import trial as trial_module
from spezi.errors import SpeziError
from spezi.trial import apply, differences, trial_copy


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
