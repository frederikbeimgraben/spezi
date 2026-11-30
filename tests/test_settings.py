"""Tests of `spezi.toml` (spec 000078) and of the block in `AGENTS.md` (spec 000079)."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import RULES_REPO, Kit

from spezi.agents import END, marker_error
from spezi.project import Project

BEGIN = "<!-- spezi:begin (written by spezi install, do not edit) -->"


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("code_dirs = []", 'code_dirs = "src"', "code_dirs"),
        ("max_elements = 25", "max_elements = 0", "max_elements"),
        ('forge = "github"', "forge = [", "spezi.toml"),
        ('forge = "github"', 'forge = "gitea"', "forge must be github, gitlab, codeberg"),
        ("code_dirs = []", "code_dir = []", "unknown key code_dir"),
    ],
)
def test_a_bad_setting_stops_each_command(
    kit: Kit, project: Path, old: str, new: str, message: str
) -> None:
    """A wrong type or forge, an unknown key or no valid TOML stops the command with code 1."""
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    for args in (("check", "--raw"), ("list", "--raw")):
        result = kit.run(project, *args)
        assert result.code == 1
        assert result.err.startswith("spezi: spezi.toml: ")
        assert message in result.err
        assert result.err.count("\n") == 1


def test_init_writes_the_settings_without_comments(kit: Kit, project: Path) -> None:
    """`spezi init` writes `spezi.toml` with each key and its default, and with no comment."""
    text = (project / "spezi.toml").read_text(encoding="utf-8")
    assert "#" not in text
    assert 'base_ref = "origin/main"' in text
    assert "max_elements = 25" in text
    assert "skills = true" in text


def test_init_writes_agents_and_claude(kit: Kit, project: Path) -> None:
    """`specs init` creates `CLAUDE.md` with the import and lists the approved A and W rules."""
    agents = (project / "AGENTS.md").read_text(encoding="utf-8")
    assert (project / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"
    assert agents.startswith(BEGIN)
    assert "spezi:A/work/questions/000043" in agents
    assert "spezi:W/specs/process/000001" in agents
    assert ":S/" not in agents and ":F/" not in agents


def test_init_keeps_an_existing_claude(kit: Kit, empty: Path) -> None:
    """`specs init` keeps a `CLAUDE.md` without the import and prints the line to add."""
    (empty / "CLAUDE.md").write_text("# Mine\n", encoding="utf-8")
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert (empty / "CLAUDE.md").read_text(encoding="utf-8") == "# Mine\n"
    assert "add the line @AGENTS.md to CLAUDE.md" in result.out


def test_the_block_keeps_the_text_around_it(kit: Kit, project: Path) -> None:
    """`specs install` replaces only the block and keeps the text before and after it."""
    path = project / "AGENTS.md"
    path.write_text(f"# Head\n\n{path.read_text(encoding='utf-8')}\n# Tail\n", encoding="utf-8")
    assert kit.run(project, "add", RULES_REPO, kit.rules_rev).code == 0
    text = path.read_text(encoding="utf-8")
    assert text.startswith("# Head\n\n" + BEGIN)
    assert text.endswith("\n# Tail\n")
    assert "example.com/team/rules:A/work/tests/000002" in text


def test_broken_markers_stop_install(kit: Kit, project: Path) -> None:
    """With a begin marker and no end marker, check and install fail and keep `AGENTS.md`."""
    path = project / "AGENTS.md"
    text = path.read_text(encoding="utf-8").replace("<!-- spezi:end -->\n", "")
    path.write_text(f"{text}\n## Mine\n\nKeep this text.\n", encoding="utf-8")
    line = text.splitlines().index(BEGIN) + 1
    for command in ("check", "install", "install"):
        result = kit.run(project, command, "--raw")
        assert result.code == 1
        assert f"AGENTS.md:{line}: the block needs one begin marker" in result.out + result.err
    assert path.read_text(encoding="utf-8") == f"{text}\n## Mine\n\nKeep this text.\n"


def test_marker_error_names_the_first_marker_out_of_place() -> None:
    """Correct markers give no error; else the error names the line of the first wrong one."""
    assert marker_error(None) is None
    assert marker_error("# Mine\n") is None
    assert marker_error(f"{BEGIN}\nx\n{END}\n") is None
    assert (marker_error(f"{END}\n{BEGIN}\n") or "").startswith("AGENTS.md:1:")
    assert (marker_error(f"a\n{BEGIN}\nb\n") or "").startswith("AGENTS.md:2:")
    assert (marker_error(f"{BEGIN}\n{BEGIN}\n{END}\n") or "").startswith("AGENTS.md:2:")
    assert (marker_error(f"{BEGIN}\n{END}\n{END}\n") or "").startswith("AGENTS.md:3:")


def test_a_file_without_block_gets_it_at_the_end(kit: Kit, project: Path) -> None:
    """`specs install` adds the block at the end of a file without it."""
    path = project / "AGENTS.md"
    path.write_text("# Mine\n", encoding="utf-8")
    assert kit.run(project, "check", "--raw").code == 1
    assert kit.run(project, "install", "--raw").code == 0
    assert path.read_text(encoding="utf-8").startswith(f"# Mine\n\n{BEGIN}")


def test_an_unknown_key_of_a_copy_stops_each_command(kit: Kit, project: Path) -> None:
    """An unknown key in a table `[upstream."<repo>"]` stops the command with one line."""
    path = project / "spezi.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace('\nref = "', '\nrev = "x"\nref = "', 1),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert result.err.startswith("spezi: spezi.toml: unknown key rev in [upstream.")


def test_check_finds_a_block_that_is_not_current(kit: Kit, project: Path) -> None:
    """A block in `AGENTS.md` that does not list the current rules is an error (spec 000274)."""
    agents = project / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    agents.write_text(text.replace(" | approved |", " | draft |", 1), encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "AGENTS.md:1: the rules for agents are not current" in result.out


def _no_forge(project: Path, ci: str) -> None:
    """Remove `forge` from `spezi.toml` and set the switch `ci`.

    Args:
        project: The root of the project.
        ci: `true` or `false`.
    """
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace('forge = "github"\n', "").replace("ci = true", f"ci = {ci}"), encoding="utf-8"
    )


def test_ci_without_forge_stops_each_command(kit: Kit, project: Path) -> None:
    """`features.ci = true` without `forge` stops each command with code 1 (spec 000255)."""
    _no_forge(project, "true")
    for args in (("check", "--raw"), ("list", "--raw")):
        result = kit.run(project, *args)
        assert result.code == 1
        assert result.err == (
            "spezi: spezi.toml: features.ci needs a forge; set forge or features.ci = false\n"
        )


def test_a_missing_forge_is_no_forge(kit: Kit, project: Path) -> None:
    """Without `forge` and with `ci` off, the project has no forge (spec 000078)."""
    _no_forge(project, "false")
    assert Project.open(project).config.forge is None
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not (project / ".github/workflows/spezi.yml").exists()


@pytest.mark.parametrize(
    ("old", "new"),
    [("\nmcp = true\n", "\nmpc = true\n"), ("\nmcp = true\n", '\nmcp = "yes"\n')],
)
def test_a_bad_switch_stops_each_command(kit: Kit, project: Path, old: str, new: str) -> None:
    """An unknown switch, or a value that is no boolean, is an error of `spezi.toml`."""
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")
    for args in (("check", "--raw"), ("install", "--raw")):
        result = kit.run(project, *args)
        assert result.code == 1
        assert result.err.startswith("spezi: spezi.toml: ")
        assert "features" in result.err


def test_check_skips_the_block_with_agents_off(kit: Kit, project: Path) -> None:
    """With `agents` off, a block in `AGENTS.md` that is not current is no error."""
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    assert "\nagents = true\n" in text
    path.write_text(
        text.replace("\nagents = true\n", "\nagents = false\n").replace(
            "\nclaude = true\n", "\nclaude = false\n"
        ),
        encoding="utf-8",
    )
    assert kit.run(project, "install", "--raw").code == 0
    (project / "AGENTS.md").write_text(f"{BEGIN}\nold text\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 0, result.out + result.err
