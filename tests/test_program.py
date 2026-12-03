"""Tests of the limit of the program (spec 000371, 000372, 000373, 000374, 000375)."""

from __future__ import annotations

import dataclasses
import os
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import Kit, git, write_rule

from spezi import cli
from spezi.setup import kit as kit_module
from spezi.setup.lock import Locked, lock_text, read_lock
from spezi.specs.project import KIT_REPO

TEAM = "example.com/team/limit"
BASE = "example.com/team/limit-base"


@contextmanager
def _newer_kit(kit: Kit) -> Generator[str]:
    """Add a commit to the kit for the time of the block.

    Args:
        kit: The kit.

    Yields:
        The new commit of the kit.
    """
    note = kit.source / "newer.txt"
    note.write_text("newer\n", encoding="utf-8")
    git(kit.source, "add", "newer.txt", env=kit.env)
    git(kit.source, "commit", "-q", "-m", "newer", env=kit.env)
    try:
        yield git(kit.source, "rev-parse", "HEAD", env=kit.env).strip()
    finally:
        git(kit.source, "reset", "-q", "--hard", kit.rev, env=kit.env)


def _commit(kit: Kit, folder: Path, number: str, lock: dict[str, str]) -> str:
    """Commit one rule and a `spezi.lock` that pins the given commits.

    Args:
        kit: The kit, for the git environment.
        folder: The folder of the repository.
        number: The number of the rule.
        lock: The commit of each repository in `spezi.lock`.

    Returns:
        The commit.
    """
    write_rule(folder, "style/shared/x", number, "rule", f"Rule {number}", "style", "A must B.")
    (folder / "spezi.lock").write_text(
        lock_text({repo: Locked("main", c, (), "sha256-x") for repo, c in lock.items()}),
        encoding="utf-8",
    )
    if not (folder / ".git").is_dir():
        git(folder, "init", "-q", "-b", "main", env=kit.env)
    git(folder, "add", "-A", env=kit.env)
    git(folder, "commit", "-q", "-m", number, env=kit.env)
    return git(folder, "rev-parse", "HEAD", env=kit.env).strip()


def _with(kit: Kit, folders: dict[str, Path]) -> Kit:
    """Return the kit with git reading more repositories from local folders.

    Args:
        kit: The kit.
        folders: The local folder of each repository.

    Returns:
        The kit with the new environment.
    """
    count = int(kit.env["GIT_CONFIG_COUNT"])
    extra = {
        key: value
        for i, (repo, folder) in enumerate(sorted(folders.items()), start=count)
        for key, value in (
            (f"GIT_CONFIG_KEY_{i}", f"url.{folder}.insteadOf"),
            (f"GIT_CONFIG_VALUE_{i}", f"https://{repo}.git"),
        )
    }
    return dataclasses.replace(
        kit, env={**kit.env, **extra, "GIT_CONFIG_COUNT": str(count + len(folders))}
    )


def _hint(repo: str, commit: str) -> str:
    """Return the hint for a newer commit that the command does not take (spec 000372).

    Args:
        repo: The repository.
        commit: The newer commit.

    Returns:
        The hint.
    """
    return f"hint: {repo} has a newer commit {commit}; this program cannot read it"


def test_update_takes_the_newest_kit_commit_that_the_program_can_read(
    kit: Kit, project: Path
) -> None:
    """`spezi update kit` stops at the own commit of the program."""
    with _newer_kit(kit):
        result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert read_lock(project)[KIT_REPO].commit == kit.rev


def test_update_shows_the_newer_commit_that_it_does_not_take(kit: Kit, project: Path) -> None:
    """`spezi update kit` names the newer commit of the kit in a hint."""
    with _newer_kit(kit) as newer:
        result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert _hint(KIT_REPO, newer) in result.out


def test_update_with_a_ref_that_the_program_cannot_read_stops(kit: Kit, project: Path) -> None:
    """`spezi update kit <ref>` with a newer commit stops and changes no file."""
    before = (project / "spezi.lock").read_text(encoding="utf-8")
    with _newer_kit(kit) as newer:
        result = kit.run(project, "update", "kit", newer, "-y", "--raw")
    assert result.code != 0
    assert f"{KIT_REPO} at {newer} needs a newer program" in result.err
    assert (project / "spezi.lock").read_text(encoding="utf-8") == before


def test_add_takes_the_newest_commit_that_the_program_can_read(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """`spezi add` skips a commit whose `spezi.lock` names a newer kit."""
    folder = tmp_path / "team"
    first = _commit(kit, folder, "000050", {KIT_REPO: kit.rev})
    more = _with(kit, {TEAM: folder})
    with _newer_kit(kit) as newer:
        second = _commit(kit, folder, "000051", {KIT_REPO: newer})
        result = more.run(project, "add", TEAM, "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert read_lock(project)[TEAM].commit == first
    assert _hint(TEAM, second) in result.out


def test_add_with_a_ref_that_the_program_cannot_read_stops(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """`spezi add <repo> <ref>` with a commit for a newer kit stops and adds nothing."""
    folder = tmp_path / "team"
    _commit(kit, folder, "000050", {KIT_REPO: kit.rev})
    more = _with(kit, {TEAM: folder})
    with _newer_kit(kit) as newer:
        second = _commit(kit, folder, "000051", {KIT_REPO: newer})
        result = more.run(project, "add", TEAM, second, "-y", "--raw")
    assert result.code != 0
    assert f"{TEAM} at {second} needs a newer program" in result.err
    assert TEAM not in read_lock(project)


def test_update_skips_an_upstream_commit_with_a_newer_kit(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """`spezi update <repo>` keeps the commit when the newer one names a newer kit."""
    folder = tmp_path / "team"
    first = _commit(kit, folder, "000050", {KIT_REPO: kit.rev})
    more = _with(kit, {TEAM: folder})
    assert more.run(project, "add", TEAM, "main", "-y", "--raw").code == 0
    with _newer_kit(kit) as newer:
        second = _commit(kit, folder, "000051", {KIT_REPO: newer})
        result = more.run(project, "update", TEAM, "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert read_lock(project)[TEAM].commit == first
    assert _hint(TEAM, second) in result.out


def test_update_skips_a_commit_with_a_transitive_upstream_with_a_newer_kit(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """A commit whose transitive upstream names a newer kit is not a commit to take."""
    base, team = tmp_path / "base", tmp_path / "team"
    old_base = _commit(kit, base, "000060", {KIT_REPO: kit.rev})
    first = _commit(kit, team, "000050", {BASE: old_base})
    more = _with(kit, {TEAM: team, BASE: base})
    with _newer_kit(kit) as newer:
        new_base = _commit(kit, base, "000061", {KIT_REPO: newer})
        second = _commit(kit, team, "000051", {BASE: new_base})
        result = more.run(project, "add", TEAM, "-r", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert read_lock(project)[TEAM].commit == first
    assert read_lock(project)[BASE].commit == old_base
    assert _hint(TEAM, second) in result.out


def test_update_without_the_own_commit_shows_a_hint(kit: Kit, project: Path) -> None:
    """A program without its own commit takes the newest commit and says so."""
    unknown = dataclasses.replace(kit, env={**kit.env, "SPEZI_KIT_REV": ""})
    with _newer_kit(kit) as newer:
        result = unknown.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert read_lock(project)[KIT_REPO].commit == newer
    assert "hint: this program does not know its kit commit" in result.out


@contextmanager
def _tags(kit: Kit, tags: dict[str, str]) -> Generator[None]:
    """Tag commits of the kit for the time of the block, each tag with a message.

    Args:
        kit: The kit.
        tags: The commit of each tag.

    Yields:
        Nothing.
    """
    for name, commit in tags.items():
        git(kit.source, "tag", "-a", "-m", name, name, commit, env=kit.env)
    try:
        yield
    finally:
        git(kit.source, "tag", "-d", *tags, env=kit.env)


def test_init_takes_the_tag_of_the_own_commit(kit: Kit, empty: Path) -> None:
    """`spezi init` takes the own commit and its tag, also when a newer tag exists."""
    with _newer_kit(kit) as newer, _tags(kit, {"v0.1.0": kit.rev, "v0.2.0": newer}):
        result = kit.run(empty, "init", "-y", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    locked = read_lock(empty)[KIT_REPO]
    assert (locked.ref, locked.commit) == ("v0.1.0", kit.rev)


def test_init_without_a_tag_takes_the_own_commit_and_the_default_branch(
    kit: Kit, empty: Path
) -> None:
    """`spezi init` takes the own commit and the default branch when no tag names the commit."""
    with _newer_kit(kit) as newer, _tags(kit, {"v0.2.0": newer}):
        result = kit.run(empty, "init", "-y", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    locked = read_lock(empty)[KIT_REPO]
    assert (locked.ref, locked.commit) == ("main", kit.rev)


def test_init_with_an_own_commit_that_the_kit_does_not_have_takes_the_highest_tag(
    kit: Kit, empty: Path
) -> None:
    """`spezi init` takes the highest tag when the kit does not have the own commit."""
    foreign = dataclasses.replace(kit, env={**kit.env, "SPEZI_KIT_REV": "f" * 40})
    with _tags(kit, {"v0.1.0": kit.rev}):
        result = foreign.run(empty, "init", "-y", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    locked = read_lock(empty)[KIT_REPO]
    assert (locked.ref, locked.commit) == ("v0.1.0", kit.rev)


def test_an_older_program_stops_the_update(kit: Kit, project: Path) -> None:
    """A program older than the kit in `spezi.lock` stops and changes no file."""
    with _newer_kit(kit) as newer:
        new = dataclasses.replace(kit, env={**kit.env, "SPEZI_KIT_REV": newer})
        assert new.run(project, "update", "kit", "-y", "--raw").code == 0
        before = (project / "spezi.lock").read_text(encoding="utf-8")
        result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code != 0
    assert f"this program is the kit at {kit.rev}, older than the kit at {newer}" in result.err
    assert "load a newer program" in result.err
    assert (project / "spezi.lock").read_text(encoding="utf-8") == before


def test_an_older_program_stops_init_without_spezi_lock_in_the_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """For `spezi init`, the error of an older program does not name `spezi.lock`."""
    monkeypatch.setattr(kit_module, "kit_rev", lambda: "old")

    def contains(_: Path, commit: str, ref: str) -> bool:
        """Tell that only the commit old is in new.

        Returns:
            True for old in new.
        """
        return (commit, ref) == ("old", "new")

    monkeypatch.setattr(kit_module, "contains", contains)
    with pytest.raises(kit_module.KitError) as error:
        kit_module.check_program(lambda: tmp_path, "new", locked=False)
    assert str(error.value) == (
        "this program is the kit at old, older than the kit at new; load a newer program"
    )


def test_git_never_asks_for_a_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each command runs with `GIT_TERMINAL_PROMPT=0`, also over another value (spec 000384)."""
    seen: list[str | None] = []

    def record(_: object) -> int:
        """Keep the value of the variable.

        Returns:
            The exit code 0.
        """
        seen.append(os.environ.get("GIT_TERMINAL_PROMPT"))
        return 0

    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "1")
    monkeypatch.setattr(cli, "dispatch", record)
    monkeypatch.setattr(sys, "argv", ["spezi", "check"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert (stop.value.code, seen) == (0, ["0"])


@pytest.mark.parametrize(
    "args",
    [("check",), ("install",), ("list",), ("add", "example.com/team/rules"), ("setup-ide", "zed")],
)
def test_a_command_outside_a_project_stops(kit: Kit, empty: Path, args: tuple[str, ...]) -> None:
    """Outside a project a command stops with one line and writes no file (spec 000383)."""
    result = (
        kit.run(empty, *args, "--raw")
        if args[0] in ("check", "install", "list")
        else kit.run(empty, *args)
    )
    assert result.code == 1
    assert "no spezi.toml here or above; run spezi init" in result.err
    assert "Traceback" not in result.err
    assert sorted(p.name for p in empty.iterdir()) == [".git"]
