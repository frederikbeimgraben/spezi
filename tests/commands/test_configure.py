"""Tests of `specs configure` and `specs remove` (spec 000086, 000087)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import tomlkit
from conftest import RULES_REPO, Kit
from script import Script, inside

from spezi.commands.configure import NO_CHOICES, configure
from spezi.setup.settings import SettingError, drop_repo, parse_value, set_key, set_repo
from spezi.specs.project import Project
from spezi.ui.ask import CancelledError


def _config(root: Path) -> dict[str, object]:
    """Return the parsed `spezi.toml`.

    Args:
        root: The root of the project.

    Returns:
        The settings.
    """
    return tomllib.loads((root / "spezi.toml").read_text(encoding="utf-8"))


def test_configure_sets_a_switch(kit: Kit, project: Path) -> None:
    """Configure with a key and a value sets the switch and runs install."""
    result = kit.run(project, "configure", "features.mcp", "false", "--raw")
    assert result.code == 0, result.out + result.err
    assert _config(project)["features"]["mcp"] is False  # type: ignore[index]
    assert not (project / ".mcp.json").exists()
    assert "D .mcp.json" in result.out


def test_configure_sets_ste_and_own(kit: Kit, project: Path) -> None:
    """Configure with a key and a value sets `ste` and `own` (spec 000267)."""
    assert kit.run(project, "configure", "ste", "false", "--raw").code == 0
    assert kit.run(project, "configure", "own", "requirements/,later/", "--raw").code == 0
    config = _config(project)
    assert config["ste"] is False
    assert config["own"] == ["requirements/", "later/"]
    result = kit.run(project, "configure", "ste", "no", "--raw")
    assert result.code == 1
    assert "ste must be true or false" in result.err


def test_configure_keeps_the_comments(kit: Kit, project: Path) -> None:
    """Configure changes only the value and keeps the comments of spezi.toml."""
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    assert kit.run(project, "configure", "code_dirs", "src,lib").code == 0
    after = (project / "spezi.toml").read_text(encoding="utf-8")
    assert after == before.replace("code_dirs = []", 'code_dirs = ["src", "lib"]')


def test_configure_stops_for_a_bad_value(kit: Kit, project: Path) -> None:
    """Configure stops with an error for a value of a different form."""
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    result = kit.run(project, "configure", "max_elements", "zero", "--raw")
    assert result.code == 1
    assert "whole number" in result.err
    assert (project / "spezi.toml").read_text(encoding="utf-8") == before


def test_configure_stops_for_claude_without_agents(kit: Kit, project: Path) -> None:
    """Configure stops when the settings break the rule of claude and agents."""
    result = kit.run(project, "configure", "features.agents", "false", "--raw")
    assert result.code == 1
    assert "features.claude needs features.agents" in result.err


def test_configure_needs_a_terminal_or_a_key(kit: Kit, project: Path) -> None:
    """Without a terminal, configure without a key stops with an error."""
    result = kit.run(project, "configure", "--raw")
    assert result.code == 1
    assert "needs a terminal" in result.err


def test_the_menu_saves_the_changes(kit: Kit, project: Path) -> None:
    """The menu changes the values in memory, and save writes them."""
    script = Script(["features.mcp = true", "max_elements = 25", "40", "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    config = _config(project)
    assert config["max_elements"] == 40
    assert config["features"]["mcp"] is False  # type: ignore[index]


def test_the_menu_changes_ste_and_own(kit: Kit, project: Path) -> None:
    """The menu changes `ste` without a question and asks a checklist for `own` (spec 000086)."""
    (project / "specs" / "requirements").mkdir(parents=True, exist_ok=True)
    script = Script(["ste = true", "own = ", ("requirements/",), "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    config = _config(project)
    assert config["ste"] is False
    assert config["own"] == ["requirements/"]
    assert "Folders with the rules of this repository only?" in script.asked


def test_the_menu_asks_no_checklist_without_choices(kit: Kit, project: Path) -> None:
    """Without a folder to choose, the menu shows a note and keeps the value."""
    script = Script(["code_dirs = ", "save"])
    with inside(kit.env, project):
        configure(Project.open(project), script)
    assert f"Folders with code: {NO_CHOICES}" in script.shown
    assert _config(project)["code_dirs"] == []


def test_the_menu_offers_the_default_file_types(kit: Kit, project: Path) -> None:
    """The checklist of `code_suffixes` offers the default types too (spec 000086, 000316)."""
    settings = project / "spezi.toml"
    text = settings.read_text(encoding="utf-8")
    settings.write_text(
        re.sub(r"(?m)^code_suffixes = .*$", 'code_suffixes = [".py"]', text), encoding="utf-8"
    )
    script = Script(["code_suffixes = .py", (".py", ".rs"), "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    assert {".py", ".rs", ".ts"} <= set(script.offered["File types of the code?"])
    assert _config(project)["code_suffixes"] == [".py", ".rs"]


def test_the_menu_does_not_add_the_project_itself(kit: Kit, project: Path) -> None:
    """The menu shows the error for `repo` of `spezi.toml` and asks no ref (spec 000396)."""
    assert kit.run(project, "configure", "repo", RULES_REPO, "--raw").code == 0
    script = Script(["add a repository", RULES_REPO, "save"])
    with inside(kit.env, project):
        configure(Project.open(project), script)
    assert (
        f"{RULES_REPO} is this project (repo in spezi.toml); a project cannot add itself"
        in script.shown
    )
    assert RULES_REPO not in _config(project).get("upstream", {})  # type: ignore[operator]


def test_the_menu_discards_the_changes(kit: Kit, project: Path) -> None:
    """Discard asks once and changes no file."""
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    script = Script(["features.ci = true", "discard", True])
    with inside(kit.env, project), pytest.raises(CancelledError):
        configure(Project.open(project), script)
    assert (project / "spezi.toml").read_text(encoding="utf-8") == before


def test_configure_none_turns_ci_off(kit: Kit, project: Path) -> None:
    """The forge `none` removes `forge` and sets `features.ci` to `false` (spec 000086)."""
    script = Script(["forge = github", "none", "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    config = _config(project)
    assert "forge" not in config
    assert config["features"]["ci"] is False  # type: ignore[index]


def test_configure_asks_the_forge_for_ci(kit: Kit, project: Path) -> None:
    """To switch on ci without a forge, the menu first asks for the forge (spec 000086)."""
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace('forge = "github"\n', "").replace("ci = true", "ci = false"), encoding="utf-8"
    )
    script = Script(["features.ci = false", "codeberg", "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    assert "Forge?" in script.asked
    config = _config(project)
    assert config["forge"] == "codeberg"
    assert config["features"]["ci"] is True  # type: ignore[index]


def test_remove_deletes_the_copy(kit: Kit, project: Path) -> None:
    """Remove deletes the table, the copy and the entry in spezi.lock."""
    assert kit.run(project, "add", RULES_REPO, "main").code == 0
    result = kit.run(project, "remove", RULES_REPO, "--raw")
    assert result.code == 0, result.out + result.err
    assert RULES_REPO not in _config(project)["upstream"]  # type: ignore[operator]
    assert not (project / "specs/.upstream/example.com").exists()
    assert RULES_REPO not in (project / "spezi.lock").read_text(encoding="utf-8")


def test_configure_keeps_an_inline_features_table() -> None:
    """A switch in an inline table or in dotted keys changes only its value (spec 000270)."""
    for text in (
        "features = { mcp = true, skills = false }\n",
        "features.mcp = true\nfeatures.skills = false\n",
    ):
        document = tomlkit.parse(text)
        set_key(document, "features.mcp", False)
        assert tomlkit.dumps(document) == text.replace("mcp = true", "mcp = false")


def test_remove_keeps_the_comments_of_the_other_tables() -> None:
    """The comments after the last key of the removed table stay (spec 000309)."""
    text = (
        '[upstream."k/k/k"]\nref = "main"\n\n[upstream."a/b/c"]\nref = "main"\n\n'
        '#keep: next\n[upstream."d/e/f"]\nref = "x"\n#  at the end\n'
    )
    middle = tomlkit.parse(text)
    drop_repo(middle, "a/b/c")
    assert '#keep: next\n[upstream."d/e/f"]' in tomlkit.dumps(middle)
    assert "a/b/c" not in tomlkit.dumps(middle)
    last = tomlkit.parse(text)
    drop_repo(last, "d/e/f")
    assert tomlkit.dumps(last).endswith('ref = "main"\n\n#keep: next\n#  at the end\n')


def test_add_then_remove_gives_the_same_text() -> None:
    """A table that goes away at the end of the file takes its empty line with it (spec 000309)."""
    for text in (
        '[project]\nname = "x"\n\n[upstream."k/k/k"]\nref = "main"\n',
        '[project]\nname = "x"\n',
        '[upstream."k/k/k"]\nref = "main"\n\n# c\n',
        "",
    ):
        added = tomlkit.parse(text)
        set_repo(added, "a/b/c", "main", ())
        removed = tomlkit.parse(tomlkit.dumps(added))
        drop_repo(removed, "a/b/c")
        assert tomlkit.dumps(removed) == text


def test_remove_stops_for_the_kit(kit: Kit, project: Path) -> None:
    """Remove stops with an error for the kit."""
    result = kit.run(project, "remove", "kit", "--raw")
    assert result.code == 1
    assert "the kit cannot be removed" in result.err


def test_remove_lists_no_unchanged_file(kit: Kit, project: Path) -> None:
    """`spezi remove` lists no file of a copy that stays as it is (spec 000077)."""
    assert kit.run(project, "add", RULES_REPO, "main").code == 0
    result = kit.run(project, "remove", RULES_REPO, "--raw")
    assert result.code == 0, result.out + result.err
    marked = [line for line in result.out.splitlines() if line[:2] in {"A ", "M ", "D "}]
    assert not [line for line in marked if "github.com/frederikbeimgraben/spezi/" in line], marked
    assert all(line.startswith("D ") for line in marked if "example.com" in line), marked


def test_the_menu_shows_the_values_of_settings_that_do_not_fit(kit: Kit, project: Path) -> None:
    """After a switch that breaks a rule, the menu shows the real values, not the defaults."""
    script = Script(["features.agents = true", "features.agents = false", "save"])
    with inside(kit.env, project):
        assert not configure(Project.open(project), script)


@pytest.mark.parametrize("text", ["\u00b2", "\u0663", "0", "-1", "1.5", str(2**63)])
def test_a_number_takes_only_the_digits_0_to_9(text: str) -> None:
    """A whole number of configure has only the digits 0 to 9 (spec 000267, 000078)."""
    with pytest.raises(SettingError, match="whole number"):
        parse_value("max_elements", text)


def test_a_number_can_be_the_highest_number_of_toml() -> None:
    """The highest whole number of TOML is a valid number (spec 000267)."""
    assert parse_value("max_elements", str(2**63 - 1)) == 2**63 - 1


@pytest.mark.parametrize(
    ("key", "text", "error"),
    [
        ("code_suffixes", ".py,rs", "start with a dot"),
        ("repo", "x", "<host>/<group>/.../<repo>"),
    ],
)
def test_configure_checks_the_form_of_a_value(key: str, text: str, error: str) -> None:
    """A file type needs a dot, and `repo` needs the form of a full name (spec 000267)."""
    with pytest.raises(SettingError, match=re.escape(error)):
        parse_value(key, text)


def test_a_file_type_without_a_dot_stops_each_command(kit: Kit, project: Path) -> None:
    """A file type without a dot in `spezi.toml` is an error (spec 000078)."""
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        re.sub(r"(?m)^code_suffixes = .*$", 'code_suffixes = ["rs"]', text), encoding="utf-8"
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "code_suffixes must start with a dot, for example .rs" in result.err


def test_the_menu_keeps_the_cursor_on_the_changed_key(kit: Kit, project: Path) -> None:
    """After a change, the menu proposes the line of the changed key (spec 000086)."""
    script = Script(["max_elements = 25", "40", "save"])
    with inside(kit.env, project):
        assert configure(Project.open(project), script)
    assert script.proposed[0] == "save"
    assert script.proposed[2] == "max_elements = 40"
