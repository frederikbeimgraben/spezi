"""Tests of the switches in `[features]` of `spezi.toml` (spec 000084)."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import Kit


def _switch(project: Path, **switches: bool) -> None:
    """Set switches of `[features]` in `spezi.toml`.

    Args:
        project: The root of the project.
        **switches: The new value of each switch.
    """
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    for name, value in switches.items():
        text = text.replace(f"\n{name} = true\n", f"\n{name} = {str(value).lower()}\n").replace(
            f"\n{name} = false\n", f"\n{name} = {str(value).lower()}\n"
        )
    path.write_text(text, encoding="utf-8")


PARTS = (
    ".mcp.json",
    ".claude/skills/spezi-write/SKILL.md",
    ".github/workflows/spezi.yml",
    "AGENTS.md",
    "CLAUDE.md",
)


def test_a_switch_off_removes_the_part(kit: Kit, project: Path) -> None:
    """`specs install` removes each part whose switch is off."""
    _switch(project, mcp=False, skills=False, ci=False, agents=False, claude=False)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    for name in PARTS:
        assert not (project / name).exists(), name
        assert f"D {name}" in result.out, name


def test_ci_off_removes_the_empty_folders(kit: Kit, project: Path) -> None:
    """`specs install` removes each empty folder above the CI file, and keeps a folder in use."""
    (project / ".github" / "other.yml").write_text("a: 1\n", encoding="utf-8")
    _switch(project, ci=False)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not (project / ".github" / "workflows").exists()
    assert (project / ".github" / "other.yml").is_file()
    (project / ".github" / "other.yml").unlink()
    (project / ".github" / "workflows").mkdir()
    assert kit.run(project, "install", "--raw").code == 0
    assert not (project / ".github").exists()


def test_mcp_off_keeps_the_other_servers(kit: Kit, project: Path) -> None:
    """`spezi install` with `mcp` off removes only the server `spezi` from `.mcp.json`."""
    path = project / ".mcp.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    other = {"command": "other"}
    path.write_text(
        json.dumps({**data, "mcpServers": {**data["mcpServers"], "other": other}}),
        encoding="utf-8",
    )
    _switch(project, mcp=False)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert json.loads(path.read_text(encoding="utf-8")) == {"mcpServers": {"other": other}}


def test_a_switch_on_writes_the_part_again(kit: Kit, project: Path) -> None:
    """`specs install` writes a part again when its switch is on again."""
    _switch(project, mcp=False, skills=False, ci=False, agents=False, claude=False)
    assert kit.run(project, "install").code == 0
    _switch(project, mcp=True, skills=True, ci=True, agents=True, claude=True)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    for name in PARTS:
        assert (project / name).is_file(), name


def test_a_changed_claude_file_stays(kit: Kit, project: Path) -> None:
    """A `CLAUDE.md` with more text stays, and install shows the line to remove."""
    path = project / "CLAUDE.md"
    path.write_text("@AGENTS.md\n\nMy notes.\n", encoding="utf-8")
    _switch(project, claude=False)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert path.is_file()
    assert "remove the line @AGENTS.md from CLAUDE.md" in result.out


def test_claude_needs_agents(kit: Kit, project: Path) -> None:
    """`claude = true` with `agents = false` stops each command with an error."""
    _switch(project, agents=False)
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "features.claude needs features.agents" in result.err


def test_update_follows_the_switches(kit: Kit, project: Path) -> None:
    """`specs update` of the kit writes no part whose switch is off."""
    _switch(project, skills=False, mcp=False)
    result = kit.run(project, "update", "kit", kit.rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert not (project / ".claude/skills").exists()
    assert not (project / ".mcp.json").exists()


def test_ci_off_does_not_read_the_gitlab_file(kit: Kit, project: Path) -> None:
    """With `ci` off, `specs install` does not stop for a `.gitlab-ci.yml` it cannot change."""
    _switch(project, ci=False)
    path = project / "spezi.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace('forge = "github"', 'forge = "gitlab"'),
        encoding="utf-8",
    )
    (project / ".gitlab-ci.yml").write_text("include: other.yml\n", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert (project / ".gitlab-ci.yml").read_text(encoding="utf-8") == "include: other.yml\n"
