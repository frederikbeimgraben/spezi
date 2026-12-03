"""Tests of the output of the command (spec 000076, 000077) and of the MCP tools (spec 000074)."""

from __future__ import annotations

import io
import os
import pty
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Kit, write_rule
from rich.console import Console

from spezi import cli
from spezi.changes import (
    Mark,
    delete_file,
    quiet_migrations,
    recording,
    repos_first,
    touching,
    write_text,
)
from spezi.checks.check import Count
from spezi.ui.view import HELP_WORDS, console, outcome, problem, report

ANSI = re.compile(r"\x1b\[")
CODES = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _on_terminal(kit: Kit, cwd: Path, *args: str, extra: tuple[tuple[str, str], ...] = ()) -> str:
    """Run the command with stdout and stderr on a terminal and return its output.

    Args:
        kit: The kit.
        cwd: The folder to run in.
        *args: The arguments.
        extra: More environment variables.

    Returns:
        The output.
    """
    main, side = pty.openpty()
    with subprocess.Popen(
        (sys.executable, "-m", "spezi", *args),
        cwd=cwd,
        env={**kit.env, "COLUMNS": "200", "TERM": "xterm-256color", **dict(extra)},
        stdout=side,
        stderr=side,
    ) as process:
        os.close(side)
        chunks: list[bytes] = []
        while True:
            try:
                chunk = os.read(main, 4096)
            except OSError:
                break
            if not chunk:
                break
            chunks.append(chunk)
        process.wait()
    os.close(main)
    return b"".join(chunks).decode("utf-8", "replace")


def test_terminal_output_has_color(kit: Kit, project: Path) -> None:
    """On a terminal, the output is formatted."""
    assert ANSI.search(_on_terminal(kit, project, "check"))


def test_raw_output_has_no_color(kit: Kit, project: Path) -> None:
    """With `--raw`, the output is plain text also on a terminal."""
    assert not ANSI.search(_on_terminal(kit, project, "list", "--raw"))


def test_help_on_terminal_has_color(kit: Kit, project: Path) -> None:
    """On a terminal, the help of `spezi` and of a command has color."""
    assert ANSI.search(_on_terminal(kit, project, "--help"))
    assert ANSI.search(_on_terminal(kit, project, "list", "--help"))


def test_usage_on_terminal_has_color(kit: Kit, project: Path) -> None:
    """On a terminal, the usage after a wrong argument has color."""
    assert ANSI.search(_on_terminal(kit, project, "list", "--wrong"))


def test_help_with_no_color_has_no_color(kit: Kit, project: Path) -> None:
    """With `NO_COLOR`, the help and the usage are plain text also on a terminal."""
    assert not ANSI.search(_on_terminal(kit, project, "--help", extra=(("NO_COLOR", "1"),)))
    assert not ANSI.search(
        _on_terminal(kit, project, "list", "--wrong", extra=(("NO_COLOR", "1"),))
    )


def test_help_in_a_pipe_has_no_color(kit: Kit, project: Path) -> None:
    """In a pipe, the help and the usage are plain text, with the words of argparse."""
    env = {**kit.env, "FORCE_COLOR": "1"}
    shown = subprocess.run(
        (sys.executable, "-m", "spezi", "--help"), cwd=project, env=env, capture_output=True
    )
    wrong = subprocess.run(
        (sys.executable, "-m", "spezi", "list", "--wrong"),
        cwd=project,
        env=env,
        capture_output=True,
    )
    assert shown.stdout.startswith(b"usage: spezi")
    assert not ANSI.search(shown.stdout.decode())
    assert wrong.returncode == 2
    assert wrong.stderr.startswith(b"usage: spezi")
    assert not ANSI.search(wrong.stderr.decode())


def test_changed_files_are_sorted_and_relative(kit: Kit, empty: Path) -> None:
    """A command lists each changed file once, sorted, relative, as in `git status --short`."""
    lines = [
        line
        for line in kit.run(empty, "init", "--forge", "github", "--raw").out.splitlines()
        if re.match(r"^[AMD] ", line)
    ]
    paths = [line[2:] for line in lines]
    assert paths == sorted(paths, key=lambda p: Path(p).parts)
    assert "A spezi.toml" in lines
    assert all(not p.startswith("/") for p in paths)


def test_the_report_comes_after_the_files(kit: Kit, empty: Path) -> None:
    """The changed files come before the report of the check, and the report is the last line."""
    out = kit.run(empty, "init", "--forge", "github", "--raw").out.splitlines()
    assert re.fullmatch(r"[0-9]+ specs, [0-9]+ upstream, [0-9]+ errors, [0-9]+ warnings", out[-1])
    assert max(i for i, line in enumerate(out) if re.match(r"^[AMD] ", line)) < len(out) - 1


def test_a_write_with_the_same_content_is_no_change(kit: Kit, project: Path) -> None:
    """`specs install` on a current project lists no file."""
    out = kit.run(project, "install", "--raw").out
    assert not [line for line in out.splitlines() if re.match(r"^[AMD] ", line)]


def test_install_does_not_write_a_file_with_the_same_content(kit: Kit, project: Path) -> None:
    """A second `spezi install` writes no file again: a read-only index stays (spec 000244)."""
    index = project / "specs/README.md"
    agents = project / "AGENTS.md"
    for path in (index, agents):
        path.chmod(0o444)
    try:
        before = {p: p.stat().st_mtime_ns for p in (index, agents)}
        result = kit.run(project, "install", "--raw")
        assert result.code == 0, result.out + result.err
        assert {p: p.stat().st_mtime_ns for p in (index, agents)} == before
    finally:
        for path in (index, agents):
            path.chmod(0o644)


def _tool_text(result: object) -> str:
    """Return the text of a tool that did not stop with an error.

    Args:
        result: The result of the tool.

    Returns:
        The text.
    """
    assert isinstance(result, str)
    return result


def test_mcp_tools_give_the_plain_results(
    kit: Kit, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The MCP tools give the same results as the commands, and only `install` writes the index."""
    for key, value in kit.env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(project)
    from spezi.servers import mcp_server

    (project / "specs" / "README.md").write_text("changed\n", encoding="utf-8")
    assert "the index is not current" in _tool_text(mcp_server.check())
    assert (project / "specs" / "README.md").read_text(encoding="utf-8") == "changed\n"
    assert "M specs/README.md" in _tool_text(mcp_server.install())
    assert "the index is not current" not in _tool_text(mcp_server.check())
    assert mcp_server.list_specs() == kit.run(project, "list", "--raw").out
    (project / "src").mkdir()
    result = _tool_text(mcp_server.new("F", "app/login", "sign-in", "Sign in", ["src"], "someone"))
    assert "A specs/requirements/functional/app/login/000001_sign-in.md" in result


def test_a_migration_has_a_blue_mark() -> None:
    """On a terminal, each migration that ran has its own line with a blue mark (§000081)."""
    screen = Console(record=True, width=200, force_terminal=True, color_system="standard")
    screen.print(outcome("updated", ("migrated: move .specs/ below specs/", "add a line")))
    assert screen.export_text(clear=False) == "✓ updated\n↻ move .specs/ below specs/\nadd a line\n"
    assert "\x1b[1;34m↻" in screen.export_text(styles=True)


def test_each_repository_has_a_green_mark() -> None:
    """On a terminal, each repository has its own line with a green mark (spec 000076, 000067)."""
    screen = Console(record=True, width=200, force_terminal=True, color_system="standard")
    message = "updated a.org/x/y to abc1\na.org/x/k is up to date at abc2"
    hints = ("add a line", "installed a.org/x/z at abc3 via a.org/x/y")
    screen.print(outcome(message, repos_first(hints)))
    assert screen.export_text(clear=False) == (
        "✓ updated a.org/x/y to abc1\n"
        "✓ a.org/x/k is up to date at abc2\n"
        "✓ installed a.org/x/z at abc3 via a.org/x/y\n"
        "add a line\n"
    )


@pytest.mark.parametrize(
    ("errors", "warnings", "color"),
    [((), (), "32"), ((), ("w",), "33"), (("e",), ("w",), "31"), (("e",), (), "31")],
)
def test_the_count_line_has_the_color_of_the_result(
    errors: tuple[str, ...], warnings: tuple[str, ...], color: str
) -> None:
    """The count line is green without findings, yellow with warnings, else red (spec 000237)."""
    screen = Console(record=True, width=200, force_terminal=True, color_system="standard")
    screen.print(report(Count(1, 2), errors, warnings, Path()))
    last = screen.export_text(styles=True).splitlines()[-1]
    assert last.startswith(f"\x1b[1;{color}m")


@pytest.mark.parametrize(
    ("args", "out", "err"),
    [(("check",), "", "spezi: interrupted\n"), (("check", "--json"), '"interrupted"', "")],
)
def test_ctrl_c_outside_a_question_gives_interrupted(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    args: tuple[str, ...],
    out: str,
    err: str,
) -> None:
    """Ctrl+C in a command gives one line and the exit code 130, no traceback (spec 000365)."""

    def interrupted(_: object) -> int:
        """Stop as Ctrl+C does.

        Raises:
            KeyboardInterrupt: Always.
        """
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "dispatch", interrupted)
    monkeypatch.setattr(sys, "argv", ["spezi", *args])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 130
    printed = capsys.readouterr()
    assert out in printed.out
    assert printed.err == err


@pytest.mark.parametrize(
    ("error", "args", "out", "err"),
    [
        (
            PermissionError(13, "Permission denied", "/p/spezi.lock"),
            ("check",),
            "",
            "spezi: /p/spezi.lock: Permission denied\n",
        ),
        (
            FileNotFoundError(2, "No such file or directory"),
            ("check", "--json"),
            '"No such file or directory"',
            "",
        ),
    ],
)
def test_an_error_of_the_system_gives_one_line(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: OSError,
    args: tuple[str, ...],
    out: str,
    err: str,
) -> None:
    """An OSError gives one line with the path and the cause, and the code 1 (spec 000366)."""

    def failing(_: object) -> int:
        """Stop with the error of the system.

        Raises:
            OSError: Always.
        """
        raise error

    monkeypatch.setattr(cli, "dispatch", failing)
    monkeypatch.setattr(sys, "argv", ["spezi", *args])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 1
    printed = capsys.readouterr()
    assert out in printed.out
    assert printed.err == err


def _to_crlf(root: Path) -> None:
    """Give each text file of a project the line ending CRLF, as `core.autocrlf=true` does.

    The copies below `specs/.upstream/` stay, as `.gitattributes` says `-text` for them.

    Args:
        root: The root of the project.
    """
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and not rel.startswith((".git/", "specs/.upstream/")):
            data = path.read_bytes()
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            path.write_bytes(data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def test_install_in_a_crlf_checkout_lists_no_file(kit: Kit, project: Path) -> None:
    """`spezi install` keeps CRLF and lists no file when only the line endings differ."""
    _to_crlf(project)
    out = kit.run(project, "install", "--raw").out
    assert not [line for line in out.splitlines() if re.match(r"^[AMD] ", line)]
    assert b"\r\n" in (project / "AGENTS.md").read_bytes()


def test_update_in_a_crlf_checkout_has_nothing_to_update(kit: Kit, project: Path) -> None:
    """`spezi update` in a CRLF checkout says `nothing to update` (spec 000351)."""
    _to_crlf(project)
    result = kit.run(project, "update", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert result.out.startswith("nothing to update\n"), result.out


def test_a_write_keeps_crlf(tmp_path: Path) -> None:
    """A write into a file with CRLF gives CRLF to the new text."""
    path = tmp_path / "file.md"
    path.write_bytes(b"a\r\nb\r\n")
    with recording() as log:
        write_text(path, "a\nc\n")
    assert path.read_bytes() == b"a\r\nc\r\n"
    assert dict(log) == {path: Mark.MODIFIED}


def test_a_file_with_its_first_content_again_is_no_change(tmp_path: Path) -> None:
    """A file that two writes give its first content again is not in the list (spec 000077)."""
    path = tmp_path / "file.md"
    path.write_text("a\n", encoding="utf-8")
    with recording() as log:
        write_text(path, "b\n")
        write_text(path, "a\n")
    assert dict(log) == {}


def test_a_file_deleted_and_written_again_is_no_change(tmp_path: Path) -> None:
    """A file that a command deletes and writes with the same content is not in the list."""
    path = tmp_path / "file.md"
    path.write_text("a\n", encoding="utf-8")
    with recording() as log:
        delete_file(path)
        write_text(path, "a\n")
    assert dict(log) == {}


def test_a_migration_without_a_change_in_the_end_gives_no_line(tmp_path: Path) -> None:
    """A migration whose file has its first content again gives no line (spec 000282)."""
    path = tmp_path / "file.md"
    path.write_text("a\n", encoding="utf-8")
    with recording() as log:
        with touching("step one"):
            write_text(path, "b\n")
        with touching("step two"):
            write_text(tmp_path / "new.md", "c\n")
        write_text(path, "a\n")
        ends = set(log)
        hints = quiet_migrations(
            ("migrated: step one", "migrated: step two", "hint: x"), lambda p: p in ends
        )
    assert hints == ("migrated: step two", "hint: x")


def _plain(text: object) -> str:
    """Return the text that the console prints for a renderable, without styles.

    Args:
        text: The renderable.

    Returns:
        The text.
    """
    screen = Console(record=True, width=200, force_terminal=True, color_system="standard")
    screen.print(text)
    return screen.export_text()


def test_an_error_with_a_line_is_a_block_with_the_message_first(tmp_path: Path) -> None:
    """An error with a file and a line shows the message, the place and the line (spec 000382)."""
    (tmp_path / "a.md").write_text("tests:\n  - tests/x.py  \n", encoding="utf-8")
    block = problem(
        "a.md:2: tests entry 'tests/x.py' names no test file (000009)", tmp_path, warning=False
    )
    assert _plain(block) == (
        "error: tests entry 'tests/x.py' names no test file (000009)\n"
        "  --> a.md:2\n"
        "   |\n"
        " 2 | - tests/x.py\n"
        "   | ^^^^^^^^^^^^\n"
    )


def test_the_bars_of_a_block_are_in_one_column(tmp_path: Path) -> None:
    """With a line number of two digits, each `|` and the `=` stay in one column (spec 000382)."""
    (tmp_path / "a.md").write_text("\n" * 11 + "word\n", encoding="utf-8")
    assert _plain(problem("a.md:12: bad word; use a short word", tmp_path, warning=False)) == (
        "error: bad word\n"
        "   --> a.md:12\n"
        "    |\n"
        " 12 | word\n"
        "    | ^^^^\n"
        "    = help: use a short word\n"
    )


def test_a_warning_has_a_yellow_warning_line(tmp_path: Path) -> None:
    """A warning starts with a yellow line `warning: <message>` (spec 000382)."""
    (tmp_path / "a.md").write_text("A long text.\n", encoding="utf-8")
    screen = Console(record=True, width=200, force_terminal=True, color_system="standard")
    screen.print(problem("a.md:1: warning: a sentence has 30 words", tmp_path, warning=True))
    first = screen.export_text(styles=True).splitlines()[0]
    assert first == "\x1b[33mwarning: a sentence has 30 words\x1b[0m"


def test_an_error_without_a_line_has_only_the_file_line(tmp_path: Path) -> None:
    """Without a line, the block has the first line and the `-->` line (spec 000382)."""
    (tmp_path / "s.json").write_text("{}\n", encoding="utf-8")
    assert _plain(
        problem("s.json: no protocol spec owns this schema file", tmp_path, warning=False)
    ) == ("error: no protocol spec owns this schema file\n  --> s.json\n")
    assert _plain(problem("no rule has this number", tmp_path, warning=False)) == (
        "error: no rule has this number\n"
    )


def test_each_other_part_of_a_message_is_a_note_or_a_help_line(tmp_path: Path) -> None:
    """A part after `; ` is a `help` line with a word of the list, else a `note` line."""
    assert _plain(problem("cancelled; no file changed", tmp_path, warning=False)) == (
        "error: cancelled\n  = note: no file changed\n"
    )
    assert _plain(
        problem("no spezi.toml here or above; run spezi init", tmp_path, warning=False)
    ) == ("error: no spezi.toml here or above\n  = help: run spezi init\n")
    assert _plain(
        problem("'a' has two commits; add a table; no file changed", tmp_path, warning=False)
    ) == ("error: 'a' has two commits\n  = help: add a table\n  = note: no file changed\n")
    assert HELP_WORDS == (
        "add",
        "change",
        "fix",
        "give",
        "pass",
        "run",
        "set",
        "switch",
        "take",
        "use",
    )


def test_a_semicolon_in_quotes_does_not_split_the_message(tmp_path: Path) -> None:
    """A `; ` in a value in quotes stays in the first part (spec 000382)."""
    assert _plain(problem("'abc; run spezi init' names no rule", tmp_path, warning=False)) == (
        "error: 'abc; run spezi init' names no rule\n"
    )


def test_a_long_line_ends_with_an_ellipsis(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A line wider than the terminal shows its start and `…` (spec 000382)."""
    monkeypatch.setenv("COLUMNS", "40")
    (tmp_path / "a.md").write_text("word " * 100 + "\n", encoding="utf-8")
    lines = _plain(problem("a.md:1: bad word", tmp_path, warning=False)).splitlines()
    assert lines[3] == " 1 | " + ("word " * 7)[:34] + "…"
    assert lines[4] == "   | " + "^" * 35


def test_an_empty_line_is_between_two_blocks(tmp_path: Path) -> None:
    """The report of the check has an empty line between two blocks (spec 000382)."""
    shown = _plain(report(Count(1, 0), ("first error", "second error"), ("a warning",), tmp_path))
    assert shown.startswith("error: first error\n\nerror: second error\n\nwarning: a warning\n")
    assert "\n\n\n" not in shown


def test_check_on_a_terminal_shows_the_block_and_raw_one_line(kit: Kit, project: Path) -> None:
    """On a terminal the check shows a block; with `--raw` one line (spec 000382, 000238)."""
    spec = next((project / "specs/.templates").glob("*.md"))
    target = project / "specs/requirements/functional/x/000001_x.md"
    target.parent.mkdir(parents=True)
    target.write_text(spec.read_text(encoding="utf-8"), encoding="utf-8")
    shown = CODES.sub("", _on_terminal(kit, project, "check")).replace("\r\n", "\n")
    assert "\n  --> specs/requirements/functional/x/000001_x.md" in shown
    assert "error: " in shown
    raw = kit.run(project, "check", "--raw").out
    assert "\nerror: " not in raw
    assert "specs/requirements/functional/x/000001_x.md:" in raw


def test_a_stop_on_a_terminal_shows_the_block_without_the_command(kit: Kit, empty: Path) -> None:
    """An error that stops a command is a block, and the command is not in it (spec 000382)."""
    shown = CODES.sub("", _on_terminal(kit, empty, "remove", "x.org/a/b")).replace("\r\n", "\n")
    assert shown.startswith("error: ")
    assert "\n  = help: run spezi init\n" in shown
    assert "Command" not in shown


def test_a_wrong_argument_on_a_terminal_shows_the_block(kit: Kit, project: Path) -> None:
    """A wrong argument on a terminal gives the usage and then a block (spec 000382)."""
    shown = CODES.sub("", _on_terminal(kit, project, "list", "--wrong")).replace("\r\n", "\n")
    assert shown.startswith("usage: spezi ")
    assert "\nerror: unrecognized arguments: --wrong\n" in shown
    assert "spezi: error:" not in shown


def test_the_program_does_not_break_a_long_line(monkeypatch: pytest.MonkeyPatch) -> None:
    """A line longer than the terminal stays one line; the terminal breaks it (spec 000389)."""
    monkeypatch.setenv("COLUMNS", "20")
    out = console()
    with out.capture() as captured:
        out.print("specs/a/000001_x.md:1: " + "word " * 10)
    assert captured.get().count("\n") == 1


def test_a_character_that_stdout_cannot_encode_becomes_a_question_mark(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A character that the encoding of stdout does not have becomes `?` (spec 000390)."""
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="ascii")

    def show(_: object) -> int:
        """Print a character that ASCII does not have.

        Returns:
            The exit code 0.
        """
        sys.stdout.write("a \u2192 b\n")
        return 0

    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(cli, "dispatch", show)
    monkeypatch.setattr(sys, "argv", ["spezi", "check"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    stream.flush()
    assert (stop.value.code, raw.getvalue()) == (0, b"a ? b\n")


_TITLE = "A rule with a title that is much wider than a narrow terminal"


def _plain_lines(text: str) -> list[str]:
    """Return the lines of a terminal output without the codes of color.

    Args:
        text: The output.

    Returns:
        The lines without spaces at the end.
    """
    return [line.rstrip() for line in CODES.sub("", text).replace("\r\n", "\n").split("\n")]


def test_show_gives_the_front_matter_without_a_frame(kit: Kit, project: Path) -> None:
    """`show` gives the front matter between two lines `---`, with no frame (spec 000076)."""
    write_rule(project, "agents/work/ask", "000101", "ask", _TITLE, "agent", "Ask: must.")
    lines = _plain_lines(_on_terminal(kit, project, "show", "000101"))
    assert lines[0] == "---"
    assert lines[1] == 'id: "000101"'
    assert "---" in lines[2:]
    assert not any(line.startswith(("╭", "│", "╰")) for line in lines)


def test_show_and_list_keep_each_line_whole_in_a_narrow_terminal(kit: Kit, project: Path) -> None:
    """In a terminal of 30 columns, `show` and `list` write each line in one piece (spec 000389)."""
    write_rule(project, "agents/work/ask", "000101", "ask", _TITLE, "agent", "Ask: must.")
    narrow = (("COLUMNS", "30"),)
    shown = _plain_lines(_on_terminal(kit, project, "show", "000101", extra=narrow))
    listed = _plain_lines(_on_terminal(kit, project, "list", extra=narrow))
    assert f"title: {_TITLE}" in shown
    assert any(line.split() == ["A", "000101", "approved", *_TITLE.split()] for line in listed)
