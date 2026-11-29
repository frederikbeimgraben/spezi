"""Tests of `specs install` (spec 000083) and of `spezi.lock` (spec 000082)."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

from conftest import KIT_SPEC_FIRST, Kit, git, replace_spec_first

COPY = "specs/.upstream/github.com/frederikbeimgraben/spezi"
RULE = f"{COPY}/workflow/specs/process/000001_precedence.md"
SKILL = ".claude/skills/spezi-check/SKILL.md"


def _changes(out: str) -> list[str]:
    """Return the lines of the changed files.

    Args:
        out: The output of the command.

    Returns:
        The lines that start with a mark.
    """
    return [line for line in out.splitlines() if line[:2] in {"A ", "M ", "D "}]


def test_install_changes_nothing_on_a_current_project(kit: Kit, project: Path) -> None:
    """`specs install` on a current project changes no file and finds no error."""
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not _changes(result.out)


def test_install_restores_a_changed_copy(kit: Kit, project: Path) -> None:
    """The check finds a changed copy, and `specs install` loads the copy again."""
    path = project / RULE
    before = path.read_text(encoding="utf-8")
    path.write_text(before + "More text.\n", encoding="utf-8")
    checked = kit.run(project, "check", "--raw")
    assert checked.code == 1
    assert "does not agree with its hash in spezi.lock" in checked.out
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {RULE}" in result.out
    assert path.read_text(encoding="utf-8") == before


def test_install_loads_a_missing_copy(kit: Kit, project: Path) -> None:
    """`specs install` loads a copy that does not exist at the commit of `spezi.lock`."""
    shutil.rmtree(project / "specs/.upstream")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert (project / RULE).is_file()


def test_install_writes_missing_kit_files(kit: Kit, project: Path) -> None:
    """`specs install` writes a missing template, CI file and `CLAUDE.md`."""
    for name in ("specs/.templates/TEMPLATE.md", ".github/workflows/spezi.yml", "CLAUDE.md"):
        (project / name).unlink()
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    for name in ("specs/.templates/TEMPLATE.md", ".github/workflows/spezi.yml", "CLAUDE.md"):
        assert f"A {name}" in result.out


def test_install_keeps_a_changed_template(kit: Kit, project: Path) -> None:
    """`specs install` keeps a template that is not the same as in the kit."""
    path = project / "specs/.templates/TEMPLATE.md"
    path.write_text("my template\n", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert path.read_text(encoding="utf-8") == "my template\n"


def test_install_stops_for_a_broken_mcp_file(kit: Kit, project: Path) -> None:
    """`specs install` stops with an error and keeps a `.mcp.json` that is no valid JSON."""
    path = project / ".mcp.json"
    path.write_text("{broken\n", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1, result.out + result.err
    assert "spezi: .mcp.json: no valid JSON:" in result.err
    assert "Traceback" not in result.err
    assert path.read_text(encoding="utf-8") == "{broken\n"


def test_install_stops_for_mcp_servers_that_are_no_object(kit: Kit, project: Path) -> None:
    """`specs install` stops with an error when `mcpServers` in `.mcp.json` is not an object."""
    path = project / ".mcp.json"
    path.write_text('{"mcpServers": []}\n', encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1, result.out + result.err
    assert "spezi: .mcp.json: mcpServers is not an object" in result.err
    assert path.read_text(encoding="utf-8") == '{"mcpServers": []}\n'


def test_install_adds_the_line_to_gitattributes(kit: Kit, project: Path) -> None:
    """`spezi install` adds the line for the copies and keeps the other lines."""
    path = project / ".gitattributes"
    path.write_text("*.png binary", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert path.read_text(encoding="utf-8") == "*.png binary\nspecs/.upstream/** -text\n"
    again = kit.run(project, "install", "--raw")
    assert not _changes(again.out)


def test_check_finds_a_missing_line_in_gitattributes(kit: Kit, project: Path) -> None:
    """`spezi check` finds a copy without the line in `.gitattributes`."""
    (project / ".gitattributes").unlink()
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert ".gitattributes: the line 'specs/.upstream/** -text' is missing" in result.out


def test_install_of_a_current_project_needs_no_network(kit: Kit, project: Path) -> None:
    """`spezi install` of a current project reads no repository (spec 000291)."""
    away = project.parent / "no-repository"
    offline = replace(
        kit,
        env={
            **kit.env,
            "GIT_CONFIG_KEY_0": f"url.{away}.insteadOf",
        },
    )
    result = offline.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not _changes(result.out)


def test_install_gives_the_kit_itself_its_mcp_entry_and_envrc(kit: Kit, empty: Path) -> None:
    """In the kit itself, `spezi install` writes `.mcp.json` and `.envrc` (spec 000083)."""
    (empty / "spezi.toml").write_text(
        'repo = "github.com/frederikbeimgraben/spezi"\nforge = "github"\n', encoding="utf-8"
    )
    (empty / "specs").mkdir()
    result = kit.run(empty, "install", "--raw")
    assert result.code == 0, result.out + result.err
    servers = json.loads((empty / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert servers["spezi"] == {"command": "nix", "args": ["run", ".", "--", "mcp"]}
    assert (empty / ".envrc").read_text(encoding="utf-8") == "use flake\n"


def test_install_names_the_replacing_spec_in_a_skill(kit: Kit, project: Path) -> None:
    """`spezi install` changes a reference in a skill to the spec that replaces it (spec 000355)."""
    git(project, "add", "-A")
    replace_spec_first(project)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {SKILL}" in result.out
    text = (project / SKILL).read_text(encoding="utf-8")
    assert "(spec 000001)" in text
    assert KIT_SPEC_FIRST not in text
    again = kit.run(project, "install", "--raw")
    assert again.code == 0, again.out + again.err
    assert not _changes(again.out)


def test_install_keeps_the_other_text_of_a_skill(kit: Kit, project: Path) -> None:
    """`spezi install` changes only the references in a skill that exists (spec 000355)."""
    path = project / SKILL
    path.write_text(path.read_text(encoding="utf-8") + "My own line.\n", encoding="utf-8")
    git(project, "add", "-A")
    replace_spec_first(project)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    text = path.read_text(encoding="utf-8")
    assert text.endswith("My own line.\n")
    assert "(spec 000001)" in text


def test_update_of_the_kit_keeps_the_replacing_spec_in_a_skill(kit: Kit, project: Path) -> None:
    """`spezi update` writes the skills with the spec that replaces a rule (spec 000355)."""
    git(project, "add", "-A")
    replace_spec_first(project)
    assert kit.run(project, "install", "--raw").code == 0
    result = kit.run(project, "update", "kit", kit.rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {SKILL}" not in result.out
    assert "(spec 000001)" in (project / SKILL).read_text(encoding="utf-8")
