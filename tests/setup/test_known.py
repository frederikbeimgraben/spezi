"""Tests of the known repositories in `repositories/` (spec 000381, 000317, 000316)."""

from __future__ import annotations

import dataclasses
import re
import tomllib
from pathlib import Path

import pytest
from conftest import RULES_REPO, Kit, git
from script import PROPOSAL, Script, inside

from spezi import cli
from spezi.setup.kit import KitError, add
from spezi.setup.known import OTHER_REPO, Known, KnownError, read_known
from spezi.specs.project import Forge, Project

RULES = Known(RULES_REPO, "The rules of the team.", ("style/python/",))
"""The known repository of the tests."""


def _listed(kit: Kit, tmp_path: Path) -> Kit:
    """Return the kit with a commit that lists the rules repository in `repositories/`.

    Args:
        kit: The kit.
        tmp_path: The temporary folder of the test.

    Returns:
        The kit with git reading the new commit of the kit.
    """
    copy = tmp_path / "listed-kit"
    git(tmp_path, "clone", "-q", str(kit.source), str(copy), env=kit.env)
    (copy / "repositories").mkdir(exist_ok=True)
    (copy / "repositories/rules.toml").write_text(
        f'repo = "{RULES.repo}"\ndescription = "{RULES.description}"\n'
        'include = ["style/python/"]\n',
        encoding="utf-8",
    )
    git(copy, "add", "-A", env=kit.env)
    git(copy, "commit", "-q", "-m", "list the rules", env=kit.env)
    rev = git(copy, "rev-parse", "HEAD", env=kit.env).strip()
    return dataclasses.replace(
        kit,
        env={
            **kit.env,
            "GIT_CONFIG_KEY_0": f"url.{copy}.insteadOf",
            "SPEZI_KIT_SOURCE": str(copy),
            "SPEZI_KIT_REV": rev,
        },
    )


def _config(root: Path) -> dict[str, object]:
    """Return the parsed `spezi.toml`.

    Args:
        root: The root of the project.

    Returns:
        The settings.
    """
    return tomllib.loads((root / "spezi.toml").read_text(encoding="utf-8"))


def test_read_known_reads_each_file_sorted(tmp_path: Path) -> None:
    """Each TOML file of `repositories/` gives one repository, sorted by its name."""
    (tmp_path / "repositories").mkdir()
    for name, repo in (("b", "example.com/b/rules"), ("a", "example.com/a/rules")):
        (tmp_path / f"repositories/{name}.toml").write_text(
            f'repo = "{repo}"\ndescription = "Rules."\ninclude = ["style/"]\n', encoding="utf-8"
        )
    assert read_known(tmp_path) == (
        Known("example.com/a/rules", "Rules.", ("style/",)),
        Known("example.com/b/rules", "Rules.", ("style/",)),
    )


def test_read_known_names_a_file_without_include(tmp_path: Path) -> None:
    """A file without `include` is an error that names the file."""
    (tmp_path / "repositories").mkdir()
    (tmp_path / "repositories/bad.toml").write_text(
        'repo = "example.com/a/rules"\ndescription = "Rules."\n', encoding="utf-8"
    )
    with pytest.raises(KnownError, match=r"repositories/bad\.toml: needs repo"):
        read_known(tmp_path)


def test_the_kit_lists_spezi_python_and_spezi_functional() -> None:
    """The kit itself lists its two style repositories."""
    known = read_known(Path(__file__).resolve().parents[2])
    assert {k.repo for k in known} >= {
        "github.com/frederikbeimgraben/spezi-python",
        "github.com/frederikbeimgraben/spezi-functional",
    }


def test_add_without_a_repository_offers_the_known_ones(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """Add without a repository offers the list, and ticks the folders of its include."""
    listed = _listed(kit, tmp_path)
    script = Script([RULES.label, "main", PROPOSAL])
    with inside(listed.env, project):
        add(Project.open(project), None, None, (), script)
    assert script.asked[0] == "Repository?"
    table = _config(project)["upstream"][RULES_REPO]  # type: ignore[index]
    assert table == {"ref": "main", "include": ["style/python/"]}


def test_add_marks_an_added_repository(kit: Kit, project: Path, tmp_path: Path) -> None:
    """A repository of `spezi.toml` is no choice; `other repository` asks for a name."""
    listed = _listed(kit, tmp_path)
    assert listed.run(project, "add", RULES_REPO, "main").code == 0
    script = Script([RULES.label])
    with inside(listed.env, project), pytest.raises(AssertionError, match=re.escape(RULES.label)):
        add(Project.open(project), None, None, (), script)
    script = Script([OTHER_REPO, RULES_REPO])
    with inside(listed.env, project), pytest.raises(KitError, match="is in spezi.toml"):
        add(Project.open(project), None, None, (), script)
    assert script.asked == ["Repository?", "Repository (<host>/<group>/.../<repo>)?"]


def test_add_without_a_repository_and_a_terminal_prints_the_list(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """Without a terminal, add prints each known repository and stops with exit code 2."""
    listed = _listed(kit, tmp_path)
    result = listed.run(project, "add", "--raw")
    assert result.code == 2
    assert f"  {RULES_REPO}: {RULES.description}" in result.err
    assert "spezi add <repo> [<ref>]" in result.err
    assert RULES_REPO not in _config(project)["upstream"]  # type: ignore[operator]


def test_init_adds_the_chosen_known_repository(kit: Kit, empty: Path, tmp_path: Path) -> None:
    """Init adds a chosen repository with its include and shows it in the summary."""
    listed = _listed(kit, tmp_path)
    script = Script([PROPOSAL, PROPOSAL, PROPOSAL, (RULES.label,), PROPOSAL, True])
    with inside(listed.env, empty):
        cli.init_project(empty, Forge.GITHUB, script)
    assert "Repositories to add?" in script.asked
    assert "Transitive upstreams" not in " ".join(script.asked)
    config = _config(empty)
    assert config["upstream"][RULES_REPO]["include"] == ["style/python/"]  # type: ignore[index]
    kit_table = config["upstream"]["github.com/frederikbeimgraben/spezi"]  # type: ignore[index]
    assert "transitive" not in kit_table
    assert (empty / "specs/.upstream" / RULES_REPO / "style/python").is_dir()
    summary = script.shown[-1]
    assert f"  repositories   {RULES_REPO}" in summary
    assert f"\n{RULES_REPO}: " in summary
