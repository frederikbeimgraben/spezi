"""Tests of `specs check` and of the checks of the conventions (spec 000065, 000007)."""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

from conftest import KIT_SPEC_FIRST, Kit, git, replace_spec_first, write_rule

from spezi.checks.check import nested, run
from spezi.specs.project import Project

KIT = "github.com/frederikbeimgraben/spezi"


def _rule(project: Path, text: str = "A name must be short.") -> Path:
    """Write one valid style rule to the project.

    Args:
        project: The root of the project.
        text: The rule text.

    Returns:
        The file.
    """
    (project / "src").mkdir(exist_ok=True)
    return write_rule(
        project, "style/code/names", "000100", "short-names", "Names are short", "style", text
    )


def test_check_passes_after_init(kit: Kit, project: Path) -> None:
    """A new project has no errors and exit code 0, and the check counts the rules of the kit."""
    result = kit.run(project, "check", "--raw")
    assert result.code == 0
    assert re.search(r"(^|\n)0 specs, [1-9][0-9]* upstream, 0 errors, 0 warnings\n$", result.out)


def test_check_changes_no_file(kit: Kit, project: Path) -> None:
    """`specs check` must not change a file."""
    _rule(project)
    before = (project / "specs" / "README.md").read_text(encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "the index is not current" in result.out
    assert (project / "specs" / "README.md").read_text(encoding="utf-8") == before


def test_install_writes_the_index(kit: Kit, project: Path) -> None:
    """`specs install` writes the index with the short form of each ID (spec 000007)."""
    _rule(project)
    result = kit.run(project, "install", "--raw")
    index = (project / "specs" / "README.md").read_text(encoding="utf-8")
    assert result.code == 0, result.out
    assert "| [000100](style/code/names/000100_" in index
    assert "S/code/names" not in index


def test_a_pipe_in_a_title_keeps_the_columns_of_the_index(kit: Kit, project: Path) -> None:
    """A `|` in a title gets a backslash in the table of the index (spec 000007)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace("Names are short", "Names | are short"),
        encoding="utf-8",
    )
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out
    index = (project / "specs" / "README.md").read_text(encoding="utf-8")
    assert "| Names \\| are short | approved |" in index


def test_check_finds_a_rule_without_must(kit: Kit, project: Path) -> None:
    """A rule text without `must` is an error with exit code 1."""
    _rule(project, "A name is short.")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "000100" in result.out


def test_check_finds_a_bad_file_name(kit: Kit, project: Path) -> None:
    """A file name that breaks the convention is an error."""
    path = _rule(project)
    path.rename(path.with_name("100_short.md"))
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "100_short.md" in result.out


def test_check_finds_a_missing_key(kit: Kit, project: Path) -> None:
    """A front matter without `owner` is an error."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace("owner: someone\n", ""), encoding="utf-8"
    )
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    rel = "specs/style/code/names/000100_short-names.md"
    assert f"{rel}:1: the front matter has no key owner ({KIT}:000009)" in result.out
    assert "None" not in result.out


def test_check_names_the_key_that_is_not_in_its_place(kit: Kit, project: Path) -> None:
    """A key in the wrong place gets the line of the key and the right order (spec 000215)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "status: approved\nowner: someone\n", "owner: someone\nstatus: approved\n"
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    assert (
        f"{rel}:5: front matter key 'owner' is not in its place; the order is id, title, kind,"
        f" status, owner, updated, implementation, scope ({KIT}:000009)"
    ) in result.out


def test_check_names_an_unknown_key_on_its_line(kit: Kit, project: Path) -> None:
    """An unknown key gets the line of the key (spec 000215)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "owner: someone\n", "owner: someone\ncolor: red\n"
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    assert f"{rel}:7: front matter key 'color' is no key of a spec ({KIT}:000113)" in result.out
    assert "is not in its place" not in result.out


def test_check_gives_the_line_of_a_spec_that_replaces_itself(kit: Kit, project: Path) -> None:
    """A spec that replaces itself gets the line of the entry (spec 000215)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "implementation: null\n", "replaces:\n  - 000100\nimplementation: null\n"
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    assert f"{rel}:9: replaces entry '000100' names the spec itself ({KIT}:000009)" in result.out


def test_a_reference_to_a_rule_without_a_valid_status_names_its_line(
    kit: Kit, project: Path
) -> None:
    """A reference to a rule with a wrong status gets its line and no `None` (spec 000215)."""
    path = _rule(project, "A name must be short.\n\nSee (spec 000101).")
    other = write_rule(project, "style/code/names", "000101", "other", "Other", "style", "Text.")
    other.write_text(
        other.read_text(encoding="utf-8").replace("status: approved", "status: old"),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    number = next(n for n, line in enumerate(lines, 1) if "(spec 000101)" in line)
    assert f"{rel}:{number}: 000101 names a rule without a valid status" in result.out
    assert "None" not in result.out


def test_check_finds_a_missing_test_function(kit: Kit, project: Path) -> None:
    """A `tests` entry needs its function in the file (spec 000400)."""
    (project / "tests").mkdir()
    (project / "tests" / "test_a.py").write_text(
        "# test_gone\nclass TestA:\n    async def test_in(self) -> None: ...\n", encoding="utf-8"
    )
    (project / "tests" / "a.test.ts").write_text('test("names_short", () => {});\n', "utf-8")
    entries = (
        "tests/test_a.py:TestA.test_in",
        "tests/a.test.ts:names_short",
        "tests/test_a.py:test_gone",
        "tests/a.test.ts:short",
    )
    path = _rule(project)
    text = path.read_text(encoding="utf-8")
    listed = "".join(f"  - {entry}\n" for entry in entries)
    path.write_text(text.replace("implementation:", f"tests:\n{listed}implementation:"), "utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    found = re.findall(
        r":(\d+): warning: tests entry '([^']+)' names no test function$", result.out, re.MULTILINE
    )
    assert found == [("11", entries[2]), ("12", entries[3])]
    assert result.out.endswith("0 errors, 2 warnings\n")


def test_check_finds_a_stale_index(kit: Kit, project: Path) -> None:
    """`specs check` fails when the index is not current."""
    (project / "specs" / "README.md").write_text("changed\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "the index is not current" in result.out


def test_check_gives_the_line(kit: Kit, project: Path) -> None:
    """An error line names the line of the key or of the reference, else line 1."""
    path = _rule(project, "A name must be short, as §000999 says.")
    path.write_text(
        path.read_text(encoding="utf-8").replace("updated: 2026-11-27", "updated: today"),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    assert f"{rel}:7: updated must be YYYY-MM-DD ({KIT}:000009)" in result.out
    assert f"{rel}:15: use (spec 000999) in place of §000999 ({KIT}:000017)" in result.out
    assert "specs/README.md:1: the index is not current" in result.out


def test_check_finds_a_path_outside_the_repository(kit: Kit, project: Path) -> None:
    """An absolute path, a path above the root or an empty path is an error (spec 000114)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "scope:\n  - src/", 'scope:\n  - src/\n  - /etc\n  - ../\n  - ""\n  - src/../src'
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    for bad in ("/etc", "../", ""):
        assert f"scope path {bad!r} is not a path in the repository ({KIT}:000114)" in result.out
    assert "'src/../src'" not in result.out


def test_check_finds_a_day_that_does_not_exist(kit: Kit, project: Path) -> None:
    """`updated: 2026-13-45` has the form but is no date of the calendar (spec 000009)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace("updated: 2026-11-27", "updated: 2026-13-45"),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert f"updated must be YYYY-MM-DD ({KIT}:000009)" in result.out


def test_check_finds_a_file_outside_the_kind_folders(kit: Kit, project: Path) -> None:
    """A file of each type that is not below a kind folder is an error of 000051."""
    (project / "specs/notes").mkdir()
    (project / "specs/notes/todo.txt").write_text("x\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"specs/notes/todo.txt:1: not below a kind folder ({KIT}:000051)" in result.out


def test_check_gives_the_line_of_the_key(kit: Kit, project: Path) -> None:
    """An error of a key names the line of the key, also when an other line has the value."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8")
        .replace("title: Names are short", "title: Names are functional")
        .replace("kind: style", "kind: functional"),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert f"{rel}:{lines.index('kind: functional') + 1}: kind 'functional'" in result.out


def test_check_gives_the_line_of_a_missing_rule_and_line_1_for_the_keys(
    kit: Kit, project: Path
) -> None:
    """A reference to a missing rule names its line; a list of keys gives line 1 (spec 000215)."""
    path = _rule(project, "A name must be short, see (spec 000999).")
    path.write_text(
        path.read_text(encoding="utf-8").replace("owner: someone\n", ""), encoding="utf-8"
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    number = next(n for n, line in enumerate(lines, 1) if "(spec 000999)" in line)
    assert f"{rel}:{number}: 000999 names no rule of the project" in result.out
    assert f"{rel}:1: the front matter has no key owner" in result.out


def test_check_finds_an_old_diagram_type(kit: Kit, project: Path) -> None:
    """A state diagram must start with `stateDiagram-v2`, not with `stateDiagram`."""
    name = "specs/structures/specs/lifecycle/000041_status-life-cycle.md"
    path = project / name
    path.parent.mkdir(parents=True)
    path.write_text(
        (kit.source / name).read_text(encoding="utf-8").replace("stateDiagram-v2", "stateDiagram"),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"a state diagram must start with stateDiagram-v2 ({KIT}:000187)" in result.out


def test_check_finds_a_reference_to_no_rule(kit: Kit, project: Path) -> None:
    """A number in the text of a spec must name a rule of the project."""
    _rule(project, "A name must be short (spec 000999).")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"000999 names no rule of the project ({KIT}:000047)" in result.out


def test_check_finds_a_reference_to_a_removed_rule(kit: Kit, project: Path) -> None:
    """A reference in a spec or in the code must not name a rule that is not in force."""
    _rule(project, "A name must be short (spec 000101).")
    old = write_rule(
        project, "style/code/names", "000101", "old-names", "Old names", "style", "Old: must go."
    )
    old.write_text(
        old.read_text(encoding="utf-8").replace("status: approved", "status: removed"),
        encoding="utf-8",
    )
    (project / "src/app.py").write_text('"""See (spec 000101)."""\n', encoding="utf-8")
    path = project / "spezi.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace("code_dirs = []", 'code_dirs = ["src"]'),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"000101 names a rule with the status removed ({KIT}:000047)" in result.out
    assert f"src/app.py:1: 000101 names a rule with the status removed ({KIT}:000047)" in result.out


def test_check_finds_a_bare_number_in_a_spec(kit: Kit, project: Path) -> None:
    """A rule number in the text of a spec gives a warning outside `(spec ...)` (000130)."""
    _rule(project, "A name must be short, as 000100 says. See `000100` and (spec 000100).")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0
    warning = f"warning: a rule number must stand in (spec ...): '000100' ({KIT}:000130)"
    assert result.out.count(warning) == 1


def test_check_allows_a_number_that_names_no_rule(kit: Kit, project: Path) -> None:
    """A number of six digits that names no rule is no rule number (000130)."""
    _rule(project, "A name must be short. The order 482913 has no rule.")
    (project / "docs").mkdir()
    (project / "docs/guide.md").write_text("Call 482913.\n", encoding="utf-8")
    git(project, "add", "docs/guide.md")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0
    assert "482913" not in result.out


def test_check_finds_a_spec_name_without_md(kit: Kit, project: Path) -> None:
    """A file with a spec name in a kind folder must end with `.md` (000016)."""
    folder = project / "specs/agents/work/ask"
    folder.mkdir(parents=True)
    for name in ("000101_ask.MD", "000102_ask.markdown", "000103_ask", "diagram.png"):
        (folder / name).write_text("text\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    for name in ("000101_ask.MD", "000102_ask.markdown", "000103_ask"):
        assert f"specs/agents/work/ask/{name}:1: file name has the wrong form ({KIT}:000016)" in (
            result.out
        )
    assert "diagram.png" not in result.out


def test_the_schema_beside_its_spec_has_a_valid_name(kit: Kit, project: Path) -> None:
    """The schema file of 000028 beside its spec is no wrong file name (spec 000016)."""
    folder = project / "specs/protocols/api/events"
    folder.mkdir(parents=True)
    (folder / "000101_event.md").write_text("text\n", encoding="utf-8")
    (folder / "000101_event.schema.json").write_text("{}\n", encoding="utf-8")
    (folder / "000102_lost.schema.json").write_text("{}\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert "000101_event.schema.json:1: file name has the wrong form" not in result.out
    assert "000102_lost.schema.json:1: file name has the wrong form" in result.out


def test_a_path_with_a_line_break_stands_in_quotes(kit: Kit, project: Path) -> None:
    """A path with `: ` or a line break stands in quotes, also in JSON (spec 000382)."""
    folder = project / "specs/agents/work/ask"
    folder.mkdir(parents=True)
    (folder / "000101_a\nb.md").write_text("text\n", encoding="utf-8")
    (folder / "000102_a: b.md").write_text("text\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "'specs/agents/work/ask/000101_a\\nb.md':1: file name has the wrong form" in result.out
    assert "'specs/agents/work/ask/000102_a: b.md':1: file name has the wrong form" in result.out
    found = json.loads(kit.run(project, "check", "--json").out)
    files = {e["file"] for e in found["errors"]}
    assert {"specs/agents/work/ask/000101_a\nb.md", "specs/agents/work/ask/000102_a: b.md"} <= files


def test_check_finds_a_bad_reference(kit: Kit, project: Path) -> None:
    """A `(spec ...)` reference holds only short forms, with `, ` between them (000017)."""
    _rule(project, "A name must be short (spec 000100 to 000102).")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "(spec 000100 to 000102) must hold only short forms of rules" in result.out


def test_check_reads_each_item_of_a_list(kit: Kit, project: Path) -> None:
    """Each item of a list must name a rule that exists (000017)."""
    _rule(project, "A name must be short (spec 000100, 000999).")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"000999 names no rule of the project ({KIT}:000047)" in result.out


def test_check_finds_an_old_reference_in_the_code(kit: Kit, project: Path) -> None:
    """A code file of `code_dirs` must not refer to a rule with `§` (spec 000017)."""
    _rule(project)
    (project / "src").mkdir(exist_ok=True)
    (project / "src/app.py").write_text('"""See §000100."""\n', encoding="utf-8")
    path = project / "spezi.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace("code_dirs = []", 'code_dirs = ["src"]'),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"src/app.py:1: use (spec 000100) in place of §000100 ({KIT}:000017)" in result.out


def test_check_skips_a_nested_git_repository(kit: Kit, project: Path) -> None:
    """A code file in a folder with its own `.git` gives no error (000406)."""
    _rule(project)
    (project / "src/vendor").mkdir(parents=True)
    (project / "src/vendor/.git").write_text(
        "gitdir: ../../.git/modules/vendor\n", encoding="utf-8"
    )
    (project / "src/vendor/lib.py").write_text('"""See §000100."""\n', encoding="utf-8")
    (project / "src/app.py").write_text('"""See §000100."""\n', encoding="utf-8")
    path = project / "spezi.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace("code_dirs = []", 'code_dirs = ["src"]'),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert "src/app.py:1:" in result.out
    assert "src/vendor" not in result.out


def test_nested_finds_a_file_of_a_submodule(tmp_path: Path) -> None:
    """A file below a folder with `.git` is nested, a file of the project is not (000406)."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "a/b").mkdir(parents=True)
    (tmp_path / "a/.git").write_text("gitdir: x\n", encoding="utf-8")
    assert nested(tmp_path, tmp_path / "a/b/c.py")
    assert not nested(tmp_path, tmp_path / "d/c.py")


def test_check_reads_each_markdown_file_that_git_tracks(kit: Kit, project: Path) -> None:
    """A Markdown file outside `specs/` follows the rule when git tracks it (000017)."""
    _rule(project)
    (project / "docs").mkdir()
    (project / "docs/guide.md").write_text("See 000100.\n", encoding="utf-8")
    (project / "docs/notes.md").write_text("See 000100.\n", encoding="utf-8")
    git(project, "add", "docs/guide.md")
    result = kit.run(project, "check", "--raw")
    warning = (
        f"docs/guide.md:1: warning: a rule number must stand in (spec ...): '000100' ({KIT}:000130)"
    )
    assert warning in result.out
    assert "docs/notes.md" not in result.out


def test_check_finds_front_matter_that_is_no_yaml(kit: Kit, project: Path) -> None:
    """A front matter that is no valid YAML is an error of 000009."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "title: Names are short", "title: Names: are short"
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    rel = "specs/style/code/names/000100_short-names.md"
    assert (
        f"{rel}:3: front matter: no valid YAML: mapping values are not allowed here (" in result.out
    )
    assert f"({KIT}:000009)" in result.out


def test_check_finds_a_rule_of_a_copy_that_it_cannot_read(kit: Kit, project: Path) -> None:
    """A rule of a copy without front matter is an error, and the check does not count it."""
    copy = project / "specs/.upstream/github.com/frederikbeimgraben/spezi"
    before = kit.run(project, "check", "--json")
    rule = next(copy.glob("workflow/specs/process/000001_*.md"))
    rule.write_text("No front matter.\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    rel = rule.relative_to(project).as_posix()
    assert result.code == 1
    assert f"{rel}:1: no front matter ({KIT}:000009)" in result.out
    assert json.loads(kit.run(project, "check", "--json").out)["upstream"] == (
        json.loads(before.out)["upstream"] - 1
    )


def test_check_finds_a_reference_to_an_own_rule_in_a_skill(kit: Kit, project: Path) -> None:
    """A file that a project gets must not name a rule of the project in a folder of `own`."""
    write_rule(project, "style/code/names", "000101", "names", "Names", "style", "Names: must.")
    config = project / "spezi.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("own = []", 'own = ["style/"]'),
        encoding="utf-8",
    )
    skill = project / ".claude/skills/spezi-check/SKILL.md"
    text = skill.read_text(encoding="utf-8")
    skill.write_text(f"{text}\nSee (spec 000101).\n", encoding="utf-8")
    line = len(text.splitlines()) + 2
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f".claude/skills/spezi-check/SKILL.md:{line}: (spec 000101) names a rule of own" in (
        result.out
    )


def test_check_finds_a_reference_to_an_own_rule_in_a_copied_spec(kit: Kit, project: Path) -> None:
    """A rule outside the folders of `own` must not name a rule of `own`."""
    write_rule(project, "style/code/names", "000101", "names", "Names", "style", "Names: must.")
    write_rule(
        project, "agents/work/ask", "000102", "ask", "Ask", "agent", "Ask (spec 000101): must."
    )
    config = project / "spezi.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("own = []", 'own = ["style/"]'),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert re.search(
        r"^specs/agents/work/ask/000102_ask\.md:[0-9]+: \(spec 000101\) names a rule of own$",
        result.out,
        re.MULTILINE,
    )


def test_check_finds_a_lock_that_does_not_agree(kit: Kit, project: Path) -> None:
    """A `ref` in `spezi.toml` that is not the `ref` in `spezi.lock` is an error (spec 000209)."""
    config = project / "spezi.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace('ref = "main"', 'ref = "develop"'), encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    lines = (project / "spezi.lock").read_text(encoding="utf-8").splitlines()
    number = next(n for n, line in enumerate(lines, 1) if line == f'[upstream."{KIT}"]')
    assert f"spezi.lock:{number}: '{KIT}' does not agree with ref or include" in result.out


def test_check_runs_no_convention_check_on_a_copy(kit: Kit, project: Path) -> None:
    """A rule of a copy without `must` gives no error of the conventions (spec 000212)."""
    copy = project / "specs/.upstream/github.com/frederikbeimgraben/spezi"
    rule = next(copy.glob("workflow/specs/process/000001_*.md"))
    rule.write_text(rule.read_text(encoding="utf-8").replace("must", "should"), encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert f"({KIT}:000021)" not in result.out
    assert rule.relative_to(project).as_posix() not in result.out


def test_check_prints_the_errors_before_the_warnings(kit: Kit, project: Path) -> None:
    """Each error line comes before each warning line (spec 000213)."""
    _rule(
        project,
        "A name is short, and this sentence has very many words so that it is much longer than"
        " the limit of twenty five words in one sentence.",
    )
    lines = kit.run(project, "check", "--raw").out.splitlines()[:-1]
    warnings = [i for i, line in enumerate(lines) if "warning: " in line]
    errors = [i for i, line in enumerate(lines) if "warning: " not in line]
    assert warnings
    assert errors
    assert max(errors) < min(warnings)


def test_an_error_of_a_folder_names_only_the_path(kit: Kit, project: Path) -> None:
    """The error of a changed copy starts with the path of its folder and no line (spec 000216)."""
    copy = project / "specs/.upstream/github.com/frederikbeimgraben/spezi"
    rule = next(copy.glob("workflow/specs/process/000001_*.md"))
    rule.write_text(f"{rule.read_text(encoding='utf-8')}\nMore.\n", encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert f"\n{copy.relative_to(project).as_posix()}: the copy does not agree" in (
        f"\n{result.out}"
    )


def test_check_tells_to_run_install_for_a_replaced_rule_in_a_skill(kit: Kit, project: Path) -> None:
    """The error for a replaced rule in a skill ends with the hint (spec 000356)."""
    git(project, "add", "-A")
    replace_spec_first(project)
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert re.search(
        rf"\.claude/skills/spezi-check/SKILL\.md:\d+: {re.escape(KIT_SPEC_FIRST)} names a rule"
        rf" that a project spec replaces; run spezi install \({re.escape(KIT)}:000049\)",
        result.out,
    )


def test_a_spec_that_is_not_utf8_is_an_error_and_no_rule(kit: Kit, project: Path) -> None:
    """A spec that is no UTF-8 gives `<path>:<line>: not UTF-8`; the commands go on."""
    path = project / "specs/requirements/functional/cli/x/000001_bad.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b'---\nid: "000001"\ntitle: Gr\xfc\xdfe\n---\n')
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert (
        f"specs/requirements/functional/cli/x/000001_bad.md:3: not UTF-8 ({KIT}:000009)"
        in result.out
    )
    assert "Traceback" not in result.err
    for args in (
        ("list",),
        ("search", "Gr"),
        ("show", "github.com/frederikbeimgraben/spezi:000025"),
    ):
        done = kit.run(project, *args)
        assert done.code == 0, done.err
        assert "Traceback" not in done.err


def test_a_copy_with_a_rule_that_is_not_utf8_gives_an_error(kit: Kit, project: Path) -> None:
    """A rule of a copy that is no UTF-8 is an error of the check and no rule (spec 000211)."""
    kit_copy = project / "specs/.upstream/github.com/frederikbeimgraben/spezi"
    rule = next(p for p in sorted(kit_copy.rglob("*.md")) if p.parent != kit_copy)
    rule.write_bytes(rule.read_bytes() + b"\n\xff\n")
    result = kit.run(project, "check", "--raw")
    relative = rule.relative_to(project).as_posix()
    assert f"{relative}:" in result.out
    assert f"not UTF-8 ({KIT}:000009)" in result.out
    assert "Traceback" not in result.err


def test_check_without_git_reads_all_markdown_files(
    kit: Kit, project: Path, tmp_path: Path
) -> None:
    """Without git, check reads each Markdown file outside a hidden folder (spec 000385)."""
    (project / "notes.md").write_text("See (spec 000999).\n", encoding="utf-8")
    (project / ".hidden").mkdir()
    (project / ".hidden/notes.md").write_text("See (spec 000998).\n", encoding="utf-8")
    empty = tmp_path / "no-git"
    empty.mkdir()
    no_git = dataclasses.replace(kit, env={**kit.env, "PATH": str(empty)})
    result = no_git.run(project, "check", "--raw")
    assert result.code == 1
    assert "notes.md:1:" in result.out
    assert "000998" not in result.out
    assert "git not found; checked all Markdown files" in result.err


def test_a_message_in_a_project_names_the_rule_of_the_kit_copy(kit: Kit, project: Path) -> None:
    """In a project, a message names a rule of the kit copy in its short form (spec 000403)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace("updated: ", "updated: x"), encoding="utf-8"
    )
    result = kit.run(project, "check", "--raw")
    assert f"updated must be YYYY-MM-DD ({KIT}:000009)" in result.out
    assert "(000009)" not in result.out


def test_a_message_in_a_project_names_no_rule_that_the_copy_does_not_have(
    kit: Kit, project: Path
) -> None:
    """In a project, a message names no rule that the kit copy does not hold (spec 000403)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "kind: style\n", "kind: style\ntests:\n  - tests/test_x.py:test_missing\n"
        ),
        encoding="utf-8",
    )
    (project / "tests").mkdir(exist_ok=True)
    (project / "tests/test_x.py").write_text("def test_other() -> None:\n    pass\n", "utf-8")
    result = kit.run(project, "check", "--raw")
    assert "names no test function\n" in result.out
    assert "000400" not in result.out


def test_a_ste_warning_in_a_project_names_the_ste_convention(kit: Kit, project: Path) -> None:
    """In a project, a STE warning names the rule for ASD-STE100 of the kit copy (spec 000403)."""
    long = " ".join(["A name must be short"] + ["and clear"] * 12) + "."
    _rule(project, long)
    result = kit.run(project, "check", "--raw")
    assert f"more than 25 ({KIT}:000025)" in result.out
    assert "000093" not in result.out


def test_check_reads_a_reference_at_a_ref(kit: Kit, project: Path) -> None:
    """A reference at a ref names a rule at this ref of the local git (spec 000407)."""
    _rule(project)
    git(project, "add", "-A")
    git(project, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "v1")
    git(project, "tag", "v1")
    _rule(
        project,
        "A name must be short (spec @v1:000100). See (spec @v1:000999), (spec @nope:000100)"
        " and (spec github.com/frederikbeimgraben/spezi@other:000999).",
    )
    result = kit.run(project, "check", "--raw")
    rel = "specs/style/code/names/000100_short-names.md"
    assert f"{rel}:15: @v1:000999 names no rule of the project at v1 ({KIT}:000047)" in result.out
    assert (
        f"warning: git does not know the ref 'nope' of (spec @nope:000100) ({KIT}:000047)"
        in result.out
    )
    assert "@v1:000100 names" not in result.out
    assert "@other:000999" not in result.out


def test_a_new_tag_counts_in_the_next_check(project: Path) -> None:
    """A tag made after a check counts in the next check of the same process (spec 000407)."""
    _rule(project, "A name must be short (spec @v2:000100).")
    git(project, "add", "-A")
    git(project, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "v1")
    before = run(Project.open(project), write=False)[2]
    git(project, "tag", "v2")
    after = run(Project.open(project), write=False)[2]
    assert any("'v2'" in line for line in before)
    assert not any("'v2'" in line for line in after)


def test_replaces_with_a_ref_names_the_rule(kit: Kit, project: Path) -> None:
    """In the front matter, a ref is only information (spec 000407)."""
    path = _rule(project)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "updated:", f'replaces:\n  - "{KIT}@v9:000002"\nupdated:', 1
        ),
        encoding="utf-8",
    )
    result = kit.run(project, "check", "--raw")
    assert "replaces entry" not in result.out
