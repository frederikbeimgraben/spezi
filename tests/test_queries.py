"""Tests of `specs resolve`, `show`, `list` and `search` (spec 000070, 000071, 000072, 000073)."""

from __future__ import annotations

from pathlib import Path

from conftest import Kit, git, write_rule

SHORT = "github.com/frederikbeimgraben/spezi:000001"
PATH = (
    "specs/.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process/"
    "000001_precedence.md"
)


def test_resolve_prints_the_path(kit: Kit, project: Path) -> None:
    """`specs resolve` prints the path of the rule for its short form (spec 000070)."""
    assert kit.run(project, "resolve", SHORT, "--raw").out == f"{PATH}\n"


def test_resolve_and_show_stop_for_a_long_form(kit: Kit, project: Path) -> None:
    """`specs resolve` and `specs show` take only the short form (spec 000070, 000071)."""
    long = "github.com/frederikbeimgraben/spezi:W/specs/process/000001"
    for command in ("resolve", "show"):
        result = kit.run(project, command, long, "--raw")
        assert result.code == 1
        assert f"{long!r} names no rule" in result.err


def test_resolve_stops_for_an_unknown_id(kit: Kit, project: Path) -> None:
    """`specs resolve` stops with an error when no rule has the ID."""
    result = kit.run(project, "resolve", "999999", "--raw")
    assert result.code == 1
    assert "999999" in result.err


def test_show_prints_the_full_text(kit: Kit, project: Path) -> None:
    """`specs show` prints the full text of the spec file."""
    path = (
        project
        / "specs/.upstream/github.com/frederikbeimgraben/spezi/workflow/specs/process"
        / "000001_precedence.md"
    )
    assert kit.run(project, "show", SHORT, "--raw").out == path.read_text(encoding="utf-8")


def test_show_stops_for_an_unknown_id(kit: Kit, project: Path) -> None:
    """`specs show` stops with an error when no rule has the ID."""
    assert kit.run(project, "show", "999999", "--raw").code == 1


def test_list_prints_one_line_for_each_rule(kit: Kit, project: Path) -> None:
    """`specs list` prints kind letter, short form, status and title, separated by tabs."""
    lines = kit.run(project, "list", "--raw").out.splitlines()
    assert (
        "W\tgithub.com/frederikbeimgraben/spezi:000001\tapproved\tA spec wins over other "
        "guidance" in lines
    )
    assert all(len(line.split("\t")) == 4 for line in lines)


def test_list_filters_by_kind(kit: Kit, project: Path) -> None:
    """`specs list <kind>` prints only the rules of this kind, for a name or a letter."""
    by_letter = kit.run(project, "list", "A", "--raw").out
    assert by_letter == kit.run(project, "list", "agent", "--raw").out
    assert by_letter
    assert all(line.startswith("A\t") for line in by_letter.splitlines())
    unknown = kit.run(project, "list", "nothing", "--raw")
    assert unknown.code == 1
    assert "unknown kind 'nothing'; use one of functional (F), non-functional (NF)," in unknown.err


def test_list_takes_the_kind_in_each_case(kit: Kit, project: Path) -> None:
    """`spezi list` takes a kind name and a kind letter in upper or lower case (spec 000227)."""
    agents = kit.run(project, "list", "agent", "--raw").out
    assert agents
    assert kit.run(project, "list", "Agent", "--raw").out == agents
    assert kit.run(project, "list", "a", "--raw").out == agents


def test_search_ignores_the_case(kit: Kit, project: Path) -> None:
    """`specs search` finds rules by title or body, and case does not change the result."""
    upper = kit.run(project, "search", "ASSUMPTION", "--raw").out
    lower = kit.run(project, "search", "assumption", "--raw").out
    assert upper == lower
    assert "000044" in upper


def test_show_names_a_file_that_is_no_rule(kit: Kit, project: Path) -> None:
    """A file with the number that is no readable rule gets a hint (spec 000071)."""
    folder = project / "specs/agents/work/ask"
    folder.mkdir(parents=True)
    (folder / "000101_ask.md").write_text("no front matter\n", encoding="utf-8")
    result = kit.run(project, "show", "000101", "--raw")
    assert result.code == 1
    assert (
        "'000101' names no rule; specs/agents/work/ask/000101_ask.md has its number, but it is no"
        " rule that can be read; run spezi check"
    ) in result.err


def test_resolve_takes_the_name_of_the_project_itself(kit: Kit, project: Path) -> None:
    """A short form with `repo` of `spezi.toml` names a rule of the project (spec 000070)."""
    settings = project / "spezi.toml"
    text = settings.read_text(encoding="utf-8")
    settings.write_text('repo = "example.com/me/self"\n' + text, encoding="utf-8")
    write_rule(project, "agents/work/ask", "000101", "ask", "Ask", "agent", "An agent must ask.")
    result = kit.run(project, "resolve", "example.com/me/self:000101", "--raw")
    assert result.code == 0, result.err
    assert result.out.startswith("specs/agents/work/ask/000101_")


def _tag_rule(project: Path) -> Path:
    """Write the rule 000101, commit it with the tag `v1` and change its text after the tag.

    Args:
        project: The root of the project.

    Returns:
        The file of the rule.
    """
    path = write_rule(project, "agents/work/ask", "000101", "ask", "Ask", "agent", "Old text.")
    git(project, "add", "-A")
    git(project, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "v1")
    git(project, "tag", "v1")
    path.write_text(path.read_text(encoding="utf-8").replace("Old text.", "New text."), "utf-8")
    return path


def test_show_at_a_ref_prints_the_text_at_the_ref(kit: Kit, project: Path) -> None:
    """`spezi show @<ref>:<number>` prints the text from the local git (spec 000071)."""
    _tag_rule(project)
    result = kit.run(project, "show", "@v1:000101", "--raw")
    assert result.code == 0, result.err
    assert "Old text." in result.out
    assert "New text." not in result.out
    unknown = kit.run(project, "show", "@nope:000101", "--raw")
    assert unknown.code == 1
    assert "git does not know the ref 'nope'" in unknown.err


def test_show_at_a_ref_of_a_copy_needs_the_ref_of_the_copy(kit: Kit, project: Path) -> None:
    """For a different repository, `spezi show` needs the `ref` of the copy (spec 000071)."""
    result = kit.run(project, "show", "github.com/frederikbeimgraben/spezi@nope:000001", "--raw")
    assert result.code == 1
    assert "the copy of github.com/frederikbeimgraben/spezi is at" in result.err


def test_resolve_at_a_ref_prints_the_path_now(kit: Kit, project: Path) -> None:
    """`spezi resolve @<ref>:<number>` prints the path of the rule now (spec 000070)."""
    path = _tag_rule(project)
    result = kit.run(project, "resolve", "@v1:000101", "--raw")
    assert result.out == f"{path.relative_to(project).as_posix()}\n"
