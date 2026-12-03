"""Tests of the questions of `specs init`, `specs add` and `specs update` (spec 000085)."""

from __future__ import annotations

import dataclasses
import io
import subprocess
import sys
import tomllib
from functools import partial
from pathlib import Path
from typing import cast

import pytest
import questionary
import questionary.prompts.common as common
from conftest import RULES_REPO, Kit, git, write_rule
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from script import PROPOSAL, Script, inside

from spezi import cli
from spezi.setup.kit import add, features_answer, ref_error, remote_repo, update
from spezi.setup.known import OTHER_REPO
from spezi.specs.project import FEATURES, Forge, Project
from spezi.ui import ask
from spezi.ui.ask import CancelledError, checklist_marks


def _same(script: Script, *_: object) -> Script:
    """Return the script for each call of `_ask`.

    Args:
        script: The script.
        *_: The arguments of `_ask`.

    Returns:
        The script.
    """
    return script


def _config(root: Path) -> dict[str, object]:
    """Return the parsed `spezi.toml`.

    Args:
        root: The root of the project.

    Returns:
        The settings.
    """
    return tomllib.loads((root / "spezi.toml").read_text(encoding="utf-8"))


def _code(root: Path, kit: Kit) -> None:
    """Add a tracked Python file in `src/` and a tracked text file in `docs/`.

    Args:
        root: The root of the project.
        kit: The kit.
    """
    (root / "src").mkdir()
    (root / "src/app.py").write_text("x = 1\n", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs/notes.txt").write_text("notes\n", encoding="utf-8")
    git(root, "add", "-A", env=kit.env)


def _run(kit: Kit, project: Path, script: Script, *argv: str) -> int:
    """Run one command in the process, with a scripted user.

    Args:
        kit: The kit.
        project: The root of the project.
        script: The user.
        *argv: The command line after `spezi`.

    Returns:
        The exit code.
    """
    with inside(kit.env, project), pytest.MonkeyPatch.context() as patch:
        patch.setattr(cli, "_ask", partial(_same, script))
        return cli.dispatch(cli.parser().parse_args([*argv, "--raw"]))


def _files(root: Path) -> dict[str, bytes]:
    """Return the bytes of each file of a project outside `.git`.

    Args:
        root: The root of the project.

    Returns:
        The bytes by path.
    """
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def _new_rule(kit: Kit) -> str:
    """Add a rule to the rules repository and commit it.

    Args:
        kit: The kit.

    Returns:
        The new commit.
    """
    write_rule(
        kit.rules,
        "agents/work/tests",
        "000003",
        "small-commits",
        "An agent makes small commits",
        "agent",
        "An agent must make small commits.",
    )
    return kit.commit_rules()


def test_update_shows_the_summary_and_asks_run_one_time(kit: Kit, project: Path) -> None:
    """Update shows each repository and the changed files, then asks Run? one time."""
    assert kit.run(project, "add", RULES_REPO, "main", "--raw").code == 0
    rev = _new_rule(kit)
    script = Script([True])
    try:
        assert _run(kit, project, script, "update") == 0
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)
    assert script.asked.count("Run?") == 1
    (text,) = script.shown
    assert f"github.com/frederikbeimgraben/spezi is up to date at {kit.rev}" in text
    assert f"{RULES_REPO}: main ({kit.rules_rev[:12]}) -> main ({rev[:12]})" in text
    assert "  A 000003 An agent makes small commits" in text
    assert "M spezi.lock" in text
    assert "specs/.upstream/" not in text
    assert (project / "specs/.upstream" / RULES_REPO / "agents/work/tests").is_dir()


def test_update_cancel_changes_no_file(kit: Kit, project: Path) -> None:
    """An answer no to Run? stops update, and no file of the project changes."""
    assert kit.run(project, "add", RULES_REPO, "main", "--raw").code == 0
    _new_rule(kit)
    before = _files(project)
    try:
        with pytest.raises(CancelledError):
            _run(kit, project, Script([False]), "update")
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)
    assert _files(project) == before


def test_update_without_a_change_does_not_ask(kit: Kit, project: Path) -> None:
    """Update without a change says nothing to update and asks no question."""
    script = Script([])
    before = _files(project)
    assert _run(kit, project, script, "update") == 0
    assert "Run?" not in script.asked
    assert _files(project) == before


def test_add_shows_the_new_repository(kit: Kit, project: Path) -> None:
    """The summary of add has the new repository with its rules and the changed files."""
    script = Script([PROPOSAL, True])
    assert _run(kit, project, script, "add", RULES_REPO, "main") == 0
    (text,) = script.shown
    assert f"{RULES_REPO}: - (-) -> main ({kit.rules_rev[:12]})" in text
    assert "  A 000002 An agent runs the tests" in text
    assert "M spezi.toml" in text


def test_init_takes_the_proposals_without_a_terminal(kit: Kit, empty: Path) -> None:
    """Without a terminal, init takes the proposals: the folders with code are code_dirs."""
    _code(empty, kit)
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    config = _config(empty)
    assert config["code_dirs"] == ["src"]
    assert config["base_ref"] == "origin/main"
    assert config["features"] == dict.fromkeys(("mcp", "agents", "claude", "ci", "skills"), True)


def test_init_writes_the_answers(kit: Kit, empty: Path) -> None:
    """Init writes the answers to spezi.toml and the login to git config --local."""
    _code(empty, kit)
    script = Script(
        [
            ("agents", "ci"),
            "gitlab",
            "origin/develop",
            ("src", "docs"),
            (".py", ".txt"),
            "example.com/group/project",
            (),
            "someone",
            True,
        ]
    )
    with inside(kit.env, empty):
        cli.init_project(empty, None, script)
    config = _config(empty)
    assert config["forge"] == "gitlab"
    assert config["base_ref"] == "origin/develop"
    assert config["code_dirs"] == ["src", "docs"]
    assert config["code_suffixes"] == [".py", ".txt"]
    assert config["repo"] == "example.com/group/project"
    assert config["features"]["mcp"] is False  # type: ignore[index]
    assert config["features"]["ci"] is True  # type: ignore[index]
    assert git(empty, "config", "--local", "gitlab.user", env=kit.env).strip() == "someone"
    assert not (empty / ".mcp.json").exists()


def test_init_asks_the_switches_first(kit: Kit, empty: Path) -> None:
    """Init asks for the switches first, and for the forge next when ci is on (spec 000316)."""
    script = Script([PROPOSAL, "github", PROPOSAL, PROPOSAL, PROPOSAL, "", True])
    with inside(kit.env, empty):
        cli.init_project(empty, None, script)
    assert script.asked[:3] == ["Parts of the kit?", "Forge?", "Base branch (base_ref)?"]
    assert _config(empty)["forge"] == "github"


def test_init_without_ci_asks_no_forge(kit: Kit, empty: Path) -> None:
    """Without ci, init asks no forge, writes no forge, and keeps the login in spezi.user."""
    script = Script([("agents",), PROPOSAL, PROPOSAL, PROPOSAL, "someone", True])
    with inside(kit.env, empty):
        cli.init_project(empty, None, script)
    assert "Forge?" not in script.asked
    assert "Your login, the owner of new specs (empty: none)?" in script.asked
    assert "forge" not in _config(empty)
    assert git(empty, "config", "--local", "spezi.user", env=kit.env).strip() == "someone"
    assert not (empty / ".github").exists()


def test_init_in_a_subfolder_turns_ci_off(kit: Kit, empty: Path) -> None:
    """Below the root of git, init warns, turns ci off and keeps .claude (spec 000397)."""
    sub = empty / "app"
    sub.mkdir()
    result = kit.run(sub, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    assert (
        f"warning: {sub.resolve()} is not the root of the git repository {empty.resolve()};"
        " features.ci is off, because the forge runs only the CI files in the root"
    ) in result.out
    config = _config(sub)
    assert config["features"]["ci"] is False  # type: ignore[index]
    assert config["forge"] == "github"
    assert (sub / ".claude").is_dir()
    assert not (sub / ".github").exists()
    assert not (empty / ".github").exists()


def test_init_in_a_subfolder_does_not_offer_ci(kit: Kit, empty: Path) -> None:
    """Below the root of git, the checklist of the parts has no ci (spec 000397)."""
    sub = empty / "app"
    sub.mkdir()
    script = Script([PROPOSAL, PROPOSAL, PROPOSAL, PROPOSAL, "", True])
    with inside(kit.env, sub):
        cli.init_project(sub, None, script)
    assert script.asked[:2] == ["Parts of the kit?", "Base branch (base_ref)?"]
    assert any("is not the root of the git repository" in text for text in script.shown)


def test_init_cancel_changes_no_file(kit: Kit, empty: Path) -> None:
    """An answer no to Run? stops init before it changes a file."""
    script = Script([PROPOSAL, "github", PROPOSAL, PROPOSAL, PROPOSAL, "", False])
    with inside(kit.env, empty), pytest.raises(CancelledError):
        cli.init_project(empty, None, script)
    assert not (empty / "spezi.toml").exists()


def test_add_asks_for_the_folders(kit: Kit, project: Path) -> None:
    """Add asks for the repository, the ref and the folders, and writes include."""
    script = Script([OTHER_REPO, RULES_REPO, "main", ("agents", "agents/work")])
    with inside(kit.env, project):
        add(Project.open(project), None, None, (), script)
    table = _config(project)["upstream"][RULES_REPO]  # type: ignore[index]
    assert table == {"ref": "main", "include": ["agents/"]}
    assert not (project / "specs/.upstream" / RULES_REPO / "style").exists()


def test_update_keeps_a_changed_template(kit: Kit, project: Path) -> None:
    """Update shows the diff of a changed template, and keep keeps the file."""
    path = project / "specs/.templates/TEMPLATE.md"
    path.write_text("my template\n", encoding="utf-8")
    script = Script(["keep"])
    with inside(kit.env, project):
        update(Project.open(project), "kit", None, script)
    assert path.read_text(encoding="utf-8") == "my template\n"
    assert any("my template" in s for s in script.shown)


def test_cancel_at_a_changed_template_changes_no_file(kit: Kit, project: Path) -> None:
    """Cancel at a changed template stops update, says so and changes no file (spec 000350)."""
    path = project / "specs/.templates/TEMPLATE.md"
    path.write_text("my template\n", encoding="utf-8")
    before = _files(project)
    with inside(kit.env, project), pytest.raises(CancelledError, match="no file changed"):
        update(Project.open(project), "kit", None, Script(["cancel"]))
    assert _files(project) == before


def test_update_stops_for_a_changed_template_without_a_terminal(kit: Kit, project: Path) -> None:
    """Without a terminal, update stops for a changed template and keeps it."""
    path = project / "specs/.templates/TEMPLATE.md"
    path.write_text("my template\n", encoding="utf-8")
    result = kit.run(project, "update", "kit", "--raw")
    assert result.code == 1
    assert "specs/.templates/TEMPLATE.md" in result.err
    assert path.read_text(encoding="utf-8") == "my template\n"


def test_update_keeps_a_changed_ci_file(kit: Kit, project: Path) -> None:
    """Update shows the diff of a changed CI file, and keep keeps the file (spec 000298)."""
    path = project / ".github/workflows/spezi.yml"
    path.write_text(path.read_text(encoding="utf-8") + "# my step\n", encoding="utf-8")
    script = Script(["keep"])
    with inside(kit.env, project):
        update(Project.open(project), "kit", None, script)
    assert path.read_text(encoding="utf-8").endswith("# my step\n")
    assert ".github/workflows/spezi.yml changed. What to do?" in script.asked


def test_update_stops_for_a_changed_ci_file_without_a_terminal(kit: Kit, project: Path) -> None:
    """Without a terminal, update stops for a changed CI file and keeps it (spec 000298)."""
    path = project / ".github/workflows/spezi.yml"
    text = path.read_text(encoding="utf-8") + "# my step\n"
    path.write_text(text, encoding="utf-8")
    result = kit.run(project, "update", "kit", "--raw")
    assert result.code == 1
    assert ".github/workflows/spezi.yml" in result.err
    assert path.read_text(encoding="utf-8") == text


def test_update_stops_for_a_removed_rule_without_a_terminal(kit: Kit, project: Path) -> None:
    """Without a terminal, update stops when the new version removes a rule that a rule names."""
    assert kit.run(project, "add", RULES_REPO, "main").code == 0
    write_rule(
        project,
        "decisions/work/naming",
        "000001",
        "use-names",
        "The project uses the names rule",
        "decision",
        f"The project must follow {RULES_REPO}:000001.",
    )
    (kit.rules / "specs/style/python/naming/000001_snake-case.md").unlink()
    kit.commit_rules()
    try:
        result = kit.run(project, "update", RULES_REPO, "--raw")
        assert result.code == 1
        assert "replaces or removes rules" in result.err
        assert (project / "specs/.upstream" / RULES_REPO / "style").is_dir()
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)


def test_add_shows_no_rule_of_an_own_folder(kit: Kit, project: Path) -> None:
    """The summary of add shows no rule of a folder of `own`, which the copy leaves out."""
    (kit.rules / "spezi.toml").write_text('own = ["style/"]\n', encoding="utf-8")
    rev = kit.commit_rules()
    script = Script([PROPOSAL, True])
    try:
        _run(kit, project, script, "add", RULES_REPO, rev)
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)
    assert any("A 000002 An agent runs the tests" in s for s in script.shown)
    assert not any("000001" in s for s in script.shown)


def test_update_shows_no_rule_of_an_own_folder(kit: Kit, project: Path) -> None:
    """The summary of update shows no rule of a folder of `own` as new on each run."""
    (kit.rules / "spezi.toml").write_text('own = ["style/"]\n', encoding="utf-8")
    rev = kit.commit_rules()
    script = Script([True])
    try:
        assert kit.run(project, "add", RULES_REPO, rev, "--raw").code == 0
        _run(kit, project, script, "update", RULES_REPO)
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)
    assert not any("000001" in s for s in script.shown)


def test_update_takes_a_skill_of_the_old_kit_as_unchanged(kit: Kit, project: Path) -> None:
    """A skill in the form of the old kit for the project is not a change of a person."""
    skill = kit.source / ".claude/skills/spezi-check/SKILL.md"
    skill.write_text(f"{skill.read_text(encoding='utf-8')}\nMore text.\n", encoding="utf-8")
    git(kit.source, "commit", "-qam", "change a skill", env=kit.env)
    rev = git(kit.source, "rev-parse", "HEAD", env=kit.env).strip()
    new = dataclasses.replace(kit, rev=rev, env={**kit.env, "SPEZI_KIT_REV": rev})
    try:
        result = new.run(project, "update", "kit", "--raw")
    finally:
        git(kit.source, "reset", "-q", "--hard", kit.rev, env=kit.env)
    assert result.code == 0, result.out + result.err
    assert (
        (project / ".claude/skills/spezi-check/SKILL.md")
        .read_text(encoding="utf-8")
        .endswith("More text.\n")
    )


@dataclasses.dataclass(frozen=True)
class _Prompt:
    """A questionary question that answers with its proposal.

    Attributes:
        answer: The proposal.
    """

    answer: object

    def unsafe_ask(self) -> object:
        """Return the proposal."""
        return self.answer


def test_each_question_shows_its_proposal(monkeypatch: pytest.MonkeyPatch) -> None:
    """On a terminal, each kind of question gives its proposal to questionary (spec 000311)."""
    shown: list[object] = []

    def prompt(message: str, **options: object) -> _Prompt:
        """Record the proposal of a question.

        Args:
            message: The question.
            **options: The options of questionary.

        Returns:
            A question that answers with the proposal.
        """
        proposal = options.get("default", options.get("choices"))
        shown.append(proposal)
        return _Prompt(proposal)

    monkeypatch.setattr(ask.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(ask.sys.stdout, "isatty", lambda: True)
    for name in ("text", "select", "confirm", "checkbox"):
        monkeypatch.setattr(ask.questionary, name, prompt)
    questions = ask.asker(yes=False, json=False)
    assert questions.text("Base?", "origin/main") == "origin/main"
    assert questions.select("Forge?", ("github", "gitlab"), "gitlab") == "gitlab"
    assert questions.confirm("Run?", default=True) is True
    questions.checkbox("Folders?", (("src", True), ("docs", False)))
    checked = shown[3]
    assert shown[:3] == ["origin/main", "gitlab", True]
    assert isinstance(checked, list)
    assert [(c.title, c.checked) for c in cast("list[questionary.Choice]", checked)] == [
        ("src", True),
        ("docs", False),
    ]


def test_a_value_of_the_command_line_replaces_its_question(kit: Kit, project: Path) -> None:
    """Add with a repository, a ref and folders asks no question (spec 000312)."""
    script = Script([])
    with inside(kit.env, project):
        add(Project.open(project), RULES_REPO, "main", ("agents/",), script)
    table = _config(project)["upstream"][RULES_REPO]  # type: ignore[index]
    assert table == {"ref": "main", "include": ["agents/"]}
    assert script.asked == []


def test_add_shows_the_own_folders_unticked(kit: Kit, project: Path) -> None:
    """Add shows an own folder unticked, and all other folders give no include (spec 000361)."""
    (kit.rules / "spezi.toml").write_text('own = ["style/"]\n', encoding="utf-8")
    rev = kit.commit_rules()
    script = Script([PROPOSAL])
    try:
        with inside(kit.env, project):
            add(Project.open(project), RULES_REPO, rev, (), script)
        assert "include" not in _config(project)["upstream"][RULES_REPO]  # type: ignore[index]
        assert not (project / "specs/.upstream" / RULES_REPO / "style").exists()
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)


@dataclasses.dataclass
class _LineAnswer(Script):
    """Take each proposal, and answer the question about the line of CLAUDE.md and Run?.

    Attributes:
        line: True or False as the answer, or None to cancel.
        run: The answer to Run?.
    """

    line: bool | None = None
    run: bool = True

    def confirm(self, message: str, default: bool, risk: str | None = None) -> bool:
        """Answer the question about the line, and take the proposal of each other question.

        Args:
            message: The question.
            default: The proposal.
            risk: The risk.

        Returns:
            The answer.

        Raises:
            CancelledError: The question about the line, when `line` is None.
        """
        match message, message.startswith("Add the line"), self.line:
            case "Run?", _, _:
                return self.run
            case _, True, None:
                raise CancelledError("cancelled; no file changed")
            case _, True, bool() as answer:
                return answer
            case _:
                return super().confirm(message, default, risk)


def test_init_asks_for_the_line_before_run(kit: Kit, empty: Path) -> None:
    """The question about the line comes before Run?, so a cancel changes no file (spec 000363)."""
    (empty / "CLAUDE.md").write_text("# Notes\n", encoding="utf-8")
    with inside(kit.env, empty), pytest.raises(CancelledError):
        cli.init_project(empty, Forge.GITHUB, _LineAnswer([PROPOSAL] * 20))
    assert not (empty / "spezi.toml").exists()
    assert (empty / "CLAUDE.md").read_text(encoding="utf-8") == "# Notes\n"
    script = _LineAnswer([PROPOSAL] * 20, line=True)
    with inside(kit.env, empty):
        cli.init_project(empty, Forge.GITHUB, script)
    assert any("  line           @AGENTS.md to CLAUDE.md" in s for s in script.shown)
    assert (empty / "CLAUDE.md").read_text(encoding="utf-8") == "# Notes\n@AGENTS.md\n"


class _EndOfInput:
    """A questionary question that gets Ctrl+D."""

    def unsafe_ask(self) -> object:
        """Stop as questionary does after Ctrl+D.

        Raises:
            EOFError: Always.
        """
        raise EOFError


@dataclasses.dataclass(frozen=True)
class _Interrupt:
    """A questionary question that gets Ctrl+C."""

    def unsafe_ask(self) -> object:
        """Stop as questionary does after Ctrl+C.

        Raises:
            KeyboardInterrupt: Always.
        """
        raise KeyboardInterrupt


def test_ctrl_c_at_a_question_gives_only_cancelled(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Ctrl+C at a question stops with cancelled, and questionary shows no text (spec 000315)."""
    monkeypatch.setattr(ask.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(ask.sys.stdout, "isatty", lambda: True)

    def prompt(*_: object, **__: object) -> _Interrupt:
        """Return a question that gets Ctrl+C.

        Returns:
            The question.
        """
        return _Interrupt()

    monkeypatch.setattr(ask.questionary, "confirm", prompt)
    with pytest.raises(CancelledError, match="no file changed"):
        ask.asker(yes=False, json=False).confirm("Run?", True)
    assert "Cancelled by user" not in capsys.readouterr().out


def test_ctrl_d_stops_like_ctrl_c(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ctrl+D at each kind of question stops the command with an error (spec 000315)."""
    monkeypatch.setattr(ask.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(ask.sys.stdout, "isatty", lambda: True)

    def prompt(*_: object, **__: object) -> _EndOfInput:
        """Return a question that gets Ctrl+D.

        Returns:
            The question.
        """
        return _EndOfInput()

    for name in ("text", "select", "confirm", "checkbox"):
        monkeypatch.setattr(ask.questionary, name, prompt)
    questions = ask.asker(yes=False, json=False)
    for question in (
        lambda: questions.text("Name?", ""),
        lambda: questions.select("Forge?", ("github",), None),
        lambda: questions.confirm("Run?", True),
        lambda: questions.checkbox("Folders?", (("a", True),)),
    ):
        with pytest.raises(CancelledError, match="no file changed"):
            question()


def test_init_shows_the_files_before_run(kit: Kit, empty: Path) -> None:
    """Init runs first in a copy and shows the kit and the files before Run? (spec 000367)."""
    script = _LineAnswer([PROPOSAL] * 20, run=False)
    with inside(kit.env, empty), pytest.raises(CancelledError):
        cli.init_project(empty, Forge.GITHUB, script)
    summary = script.shown[-1]
    assert "  forge          github" in summary
    assert "A spezi.toml" in summary
    assert "A specs/.templates/TEMPLATE.md" in summary
    assert not (empty / "spezi.toml").exists()


def test_init_summary_shows_the_settings_table(kit: Kit, empty: Path) -> None:
    """The summary of init has the table of the answers, the copies and the files (spec 000368)."""
    script = Script([("agents", "ci", "skills"), PROPOSAL, PROPOSAL, PROPOSAL, "someone", False])
    with inside(kit.env, empty), pytest.raises(CancelledError):
        cli.init_project(empty, Forge.GITLAB, script)
    settings, copies, files = script.shown[-1].split("\n\n")
    assert settings.splitlines() == [
        "Settings:",
        "  forge          gitlab",
        "  base_ref       origin/main",
        "  code_dirs      -",
        "  code_suffixes  .go, .java, .js, .kt, .nix, .py, .rs, .sh, .ts",
        "  repo           -",
        "  repositories   -",
        "  features       agents, ci, skills (off: mcp, claude)",
        "  login          someone (git config --local gitlab.user)",
    ]
    (line,) = copies.splitlines()
    assert line.startswith("github.com/frederikbeimgraben/spezi: ")
    assert f" ({kit.rev[:12]}), " in line
    assert line.endswith(" rules")
    assert " 000001 " not in script.shown[-1]
    assert "A spezi.toml" in files.splitlines()


def test_init_keeps_a_file_that_git_ignores(kit: Kit, empty: Path) -> None:
    """A file of the project that the copy does not get stays as it is (spec 000367)."""
    (empty / ".gitignore").write_text("CLAUDE.md\n", encoding="utf-8")
    (empty / "CLAUDE.md").write_text("# mine\n", encoding="utf-8")
    with inside(kit.env, empty):
        cli.init_project(empty, Forge.GITHUB, _LineAnswer([PROPOSAL] * 20, line=False))
    assert (empty / "CLAUDE.md").read_text(encoding="utf-8") == "# mine\n"
    assert (empty / "spezi.toml").is_file()


def test_the_repo_proposal_leaves_out_a_port_and_takes_a_lower_case_host(tmp_path: Path) -> None:
    """The proposal for `repo` takes the URL of `git remote origin` without a port (spec 000316)."""
    cases = {
        "ssh://git@GitHub.com:22/o/r.git": "github.com/o/r",
        "git@github.com:o/r.git": "github.com/o/r",
        "https://gitlab.example.com:8443/g/s/Repo/": "gitlab.example.com/g/s/Repo",
    }
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    subprocess.run(("git", "remote", "add", "origin", "x"), cwd=tmp_path, check=True)
    for url, name in cases.items():
        subprocess.run(("git", "remote", "set-url", "origin", url), cwd=tmp_path, check=True)
        assert remote_repo(tmp_path) == name, url


def test_ctrl_d_stops_each_kind_of_real_question(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ctrl+D stops a select, a checklist, a text with a proposal and a yes-or-no question.

    The questions of questionary read the key presses from a pipe (spec 000315).
    """
    monkeypatch.setattr(ask.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(ask.sys.stdout, "isatty", lambda: True)
    questions = ask.asker(yes=False, json=False)
    for question in (
        lambda: questions.select("Forge?", ("github", "gitlab"), None),
        lambda: questions.checkbox("Parts?", (("ci", True), ("agents", False))),
        lambda: questions.text("Base?", "origin/main"),
        lambda: questions.confirm("Run?", True),
    ):
        with create_pipe_input() as pipe:
            for name in ("text", "select", "confirm", "checkbox"):
                real = getattr(questionary, name)
                monkeypatch.setattr(
                    ask.questionary, name, partial(real, input=pipe, output=DummyOutput())
                )
            pipe.send_text("\x04\r")
            with pytest.raises(CancelledError):
                question()
            monkeypatch.undo()
            monkeypatch.setattr(ask.sys.stdin, "isatty", lambda: True)
            monkeypatch.setattr(ask.sys.stdout, "isatty", lambda: True)


def test_a_typed_ref_that_does_not_exist_asks_again(kit: Kit, project: Path) -> None:
    """A typed ref that the repository does not have gives the error of the question (000317)."""
    with inside(kit.env, project):
        assert ref_error(RULES_REPO, "main") is None
        assert ref_error(RULES_REPO, "a" * 40) is None
        assert ref_error(RULES_REPO, "") == "type a ref"
        assert ref_error(RULES_REPO, "nonexist-ref") == (
            f"{RULES_REPO} has no tag or branch 'nonexist-ref'; type a full commit"
        )


def test_a_checklist_without_utf8_shows_ascii_marks(monkeypatch: pytest.MonkeyPatch) -> None:
    """On a stdout without UTF-8, a checklist shows [x] and [ ] (spec 000390)."""
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="ascii"))
    names = ("INDICATOR_SELECTED", "INDICATOR_UNSELECTED")
    with checklist_marks():
        assert tuple(vars(common)[n] for n in names) == ("[x]", "[ ]")
    assert tuple(vars(common)[n] for n in names) == ("●", "○")


def test_claude_without_agents_asks_again_with_the_last_answer() -> None:
    """`claude` without `agents` asks again, with the last answer on (spec 000316)."""
    script = Script([("mcp", "claude"), ("mcp", "agents", "claude")])
    assert features_answer(script) == ("mcp", "agents", "claude")
    assert script.proposed == [FEATURES, ("mcp", "claude")]
