"""Tests of the trial copy of `spezi update` and `spezi add` (spec 000349, 000357)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from spezi.changes import Mark
from spezi.setup.trial import apply, differences, trial_copy


def _project(tmp_path: Path, *, relative: bool) -> Path:
    """Make a git project whose folder `specs` and file `NOTES.md` are links to a store.

    Args:
        tmp_path: The folder of the test.
        relative: True for relative links.

    Returns:
        The root of the project.
    """
    store = tmp_path / "store"
    (store / "specs").mkdir(parents=True)
    (store / "specs" / "a.md").write_text("old\n", encoding="utf-8")
    (store / "NOTES.md").write_text("notes\n", encoding="utf-8")
    root = tmp_path / "project"
    root.mkdir()
    (root / "specs").symlink_to("../store/specs" if relative else store / "specs")
    (root / "NOTES.md").symlink_to("../store/NOTES.md" if relative else store / "NOTES.md")
    subprocess.run(("git", "init", "-q"), cwd=root, check=True)
    subprocess.run(("git", "add", "-A"), cwd=root, check=True)
    return root


def test_the_trial_run_changes_no_file_behind_a_link(tmp_path: Path) -> None:
    """A change in the trial copy leaves the files behind the links as they are."""
    for relative in (False, True):
        root = _project(tmp_path / str(relative), relative=relative)
        with trial_copy(root) as trial:
            (trial.root / "specs" / "a.md").write_text("new\n", encoding="utf-8")
            (trial.root / "NOTES.md").write_text("more\n", encoding="utf-8")
            changes = differences(root, trial)
        assert changes == ((Mark.MODIFIED, "NOTES.md"), (Mark.MODIFIED, "specs/a.md"))
        assert (root / "specs" / "a.md").read_text(encoding="utf-8") == "old\n"
        assert (root / "NOTES.md").read_text(encoding="utf-8") == "notes\n"


def test_yes_writes_through_the_link(tmp_path: Path) -> None:
    """After the answer yes, the changes go into the files behind the links."""
    root = _project(tmp_path, relative=False)
    with trial_copy(root) as trial:
        (trial.root / "specs" / "a.md").write_text("new\n", encoding="utf-8")
        (trial.root / "NOTES.md").write_text("more\n", encoding="utf-8")
        apply(root, trial, differences(root, trial))
    assert (root / "specs").is_symlink()
    assert (root / "NOTES.md").is_symlink()
    assert (tmp_path / "store" / "specs" / "a.md").read_text(encoding="utf-8") == "new\n"
    assert (tmp_path / "store" / "NOTES.md").read_text(encoding="utf-8") == "more\n"
