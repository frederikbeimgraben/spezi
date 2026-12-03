"""The command `spezi`: check and manage the specs of a project.

Usage:
    spezi --version
    spezi check
    spezi install
    spezi init [<dir>] [--forge github|gitlab|codeberg] [--yes]
    spezi update [<repo> [<ref>]] [--yes] [-r]
    spezi add [<repo> [<ref>]] [--include <folder>]... [--yes] [-r]
    spezi configure [<key> <value>] [--yes]
    spezi remove <repo>
    spezi setup-ide zed|code [--yes]
    spezi new <kind> <area>/<topic> <name> "<title>" --scope <path>... [--owner <login>]
    spezi resolve <id>
    spezi show <id>
    spezi list [<kind>]
    spezi search <text>
    spezi mcp
    spezi lsp

Each command except `mcp` and `lsp` takes `--raw` or `--json`, before or after the command.
On a terminal, `init`, `add`, `update` and `configure` ask questions; `--yes` takes the
proposals instead (spec 000085).
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import sys
from collections.abc import Callable, Mapping
from enum import Enum, StrEnum, auto
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, NoReturn, override

from rich.console import Console, Group, RenderableType
from rich.style import StyleType
from rich.text import Text
from rich_argparse import RichHelpFormatter

from spezi.changes import (
    MIGRATED,
    Mark,
    lines,
    quiet_migrations,
    recording,
    repos_first,
    undoing,
)
from spezi.checks.check import run, summary
from spezi.commands import queries
from spezi.commands.configure import configure, set_value
from spezi.commands.new import new
from spezi.errors import SpeziError
from spezi.setup import ide
from spezi.setup.devshell import init_hints, update_hint
from spezi.setup.install import install
from spezi.setup.kit import (
    InitPlan,
    KitError,
    Start,
    add,
    answer_rows,
    planned_init,
    remove,
    set_owner,
    update,
    write_init,
)
from spezi.setup.known import NoRepoError
from spezi.setup.lock import LOCK_NAME
from spezi.setup.review import init_summary, summary_lines
from spezi.setup.transitive import conflicts
from spezi.setup.trial import Change, Trial, apply, differences, trial_copy
from spezi.specs.cite import cite, kit_numbers
from spezi.specs.project import KIT_REPO, Forge, Project
from spezi.specs.refs import NO_GIT
from spezi.ui import data
from spezi.ui.ask import Ask, CancelledError, asker
from spezi.ui.spinner import show
from spezi.ui.view import console, file_list, outcome, problem, report, spec_text, table
from spezi.version import package_version

if TYPE_CHECKING:
    from _typeshed import SupportsWrite


class _Help(RichHelpFormatter):
    """The help in the colors of the other output, with the words of argparse (spec 000076)."""

    styles: ClassVar[dict[str, StyleType]] = {
        **RichHelpFormatter.styles,
        "argparse.prog": "bold cyan",
        "argparse.args": "bold cyan",
        "argparse.groups": "bold",
        "argparse.metavar": "cyan",
    }
    group_name_formatter: ClassVar[Callable[[str], str]] = str
    help_markup: ClassVar[bool] = False
    text_markup: ClassVar[bool] = False


def _colored(stream: SupportsWrite[str]) -> bool:
    """Tell if the help on a stream has color (spec 000076).

    Args:
        stream: The stream of the help.

    Returns:
        True when the stream is a terminal and `NO_COLOR` is not set.
    """
    return isinstance(stream, io.TextIOBase) and stream.isatty() and "NO_COLOR" not in os.environ


class _Command(StrEnum):
    """A command of `spezi`."""

    CHECK = "check"
    INSTALL = "install"
    INIT = "init"
    UPDATE = "update"
    ADD = "add"
    CONFIGURE = "configure"
    REMOVE = "remove"
    SETUP_IDE = "setup-ide"
    NEW = "new"
    RESOLVE = "resolve"
    SHOW = "show"
    LIST = "list"
    SEARCH = "search"
    MCP = "mcp"
    LSP = "lsp"


class _UsageError(SpeziError):
    """The command line has a wrong argument."""


class _Parser(argparse.ArgumentParser):
    """The parser of the command line.

    It colors its help and its usage only on a terminal (spec 000076). It stops with
    `{"error": ...}` when the command line has `--json` (spec 000080).
    """

    @override
    def error(self, message: str) -> NoReturn:
        """Stop for a wrong argument.

        Args:
            message: The error of argparse.

        On a terminal without `--raw`, the error after the usage is a block (spec 000382).

        Raises:
            UsageError: The command line has `--json`.
        """
        match "--json" in sys.argv[1:], sys.stderr.isatty() and "--raw" not in sys.argv[1:]:
            case True, _:
                raise _UsageError(message)
            case False, True:
                self.print_usage(sys.stderr)
                Console(stderr=True, highlight=False, soft_wrap=True).print(
                    problem(message, Path.cwd(), warning=False), markup=False
                )
                sys.exit(2)
            case _:
                super().error(message)

    @override
    def _get_formatter(self) -> argparse.HelpFormatter:
        """Return the formatter, with color for each stream.

        Returns:
            The formatter.
        """
        return _Help(prog=self.prog, console=Console(force_terminal=True))

    @override
    def _print_message(self, message: str, file: SupportsWrite[str] | None = None) -> None:
        """Write a message, plain when its stream must have no color.

        Args:
            message: The message, with color.
            file: The stream, or None for stderr.
        """
        stream = file or sys.stderr
        super()._print_message(
            message if _colored(stream) else Text.from_ansi(message).plain, stream
        )


def parser() -> argparse.ArgumentParser:
    """Return the parser of the command line."""
    root = _Parser(prog="spezi", description="Check and manage the specs of a project.")
    root.add_argument(
        "--version",
        action="version",
        version=f"spezi {package_version()}",
        help="print the version of the program",
    )
    first = root.add_mutually_exclusive_group()
    first.add_argument("--raw", action="store_true", help="print plain text (spec 000080)")
    first.add_argument("--json", action="store_true", help="print the data as JSON")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="check the specs; change no file")
    commands.add_parser(
        "install", help="load the copies, write missing files and the index, then check"
    )
    start = commands.add_parser("init", help="install the kit in a project")
    start.add_argument("dir", nargs="?", default=".")
    start.add_argument("--forge", choices=tuple(Forge))
    renew = commands.add_parser("update", help="resolve the refs again and replace the copies")
    renew.add_argument("repo", nargs="?", help="a repository, or kit; without it each one")
    renew.add_argument("ref", nargs="?", help="a new tag, branch or commit")
    more = commands.add_parser("add", help="add the copy of a repository")
    more.add_argument("repo", nargs="?", help="the repository; without it the command asks")
    more.add_argument("ref", nargs="?", help="a tag, branch or commit; else the newest tag")
    more.add_argument("--include", action="append", default=[], metavar="folder")
    setting = commands.add_parser("configure", help="change spezi.toml, then install")
    setting.add_argument("key", nargs="?", help="for example features.mcp; without it a menu")
    setting.add_argument("value", nargs="?", help="for example false, 25, origin/main or src,lib")
    commands.add_parser("remove", help="remove the copy of a repository").add_argument("repo")
    commands.add_parser(
        "setup-ide", help="write the extension of the language server for an editor"
    ).add_argument("editor", choices=tuple(ide.Editor))
    for name in ("update", "add"):
        commands.choices[name].add_argument(
            "-r",
            "--recursive",
            action="store_true",
            help="copy each transitive upstream without a question",
        )
    for name in ("init", "update", "add", "configure", "setup-ide"):
        commands.choices[name].add_argument(
            "-y",
            "--yes",
            "--non-interactive",
            dest="yes",
            action="store_true",
            help="ask nothing; take the proposals",
        )
    create = commands.add_parser("new", help="create a new spec from its template")
    create.add_argument("kind")
    create.add_argument("path", metavar="area/topic")
    create.add_argument("name")
    create.add_argument("title")
    create.add_argument("--owner")
    create.add_argument(
        "--scope", action="append", required=True, metavar="path", help="a path of the rule"
    )
    commands.add_parser("resolve", help="print the path of a rule").add_argument(
        "id", help="a rule ID, for example 000017 or <repo>:000017"
    )
    commands.add_parser("show", help="print the full text of a spec").add_argument(
        "id", help="a rule ID, for example 000017 or <repo>:000017"
    )
    commands.add_parser("list", help="list every rule, or the rules of one kind").add_argument(
        "kind", nargs="?", help="a kind name or a kind letter"
    )
    commands.add_parser("search", help="list the rules that hold a text").add_argument(
        "text", help="the text to find in the title or the body; case does not change the result"
    )
    for name, sub in commands.choices.items():
        if name not in ("mcp", "lsp"):
            form = sub.add_mutually_exclusive_group()
            form.add_argument(
                "--raw", action="store_true", default=argparse.SUPPRESS, help="print plain text"
            )
            form.add_argument(
                "--json",
                action="store_true",
                default=argparse.SUPPRESS,
                help="print the data as JSON",
            )
    commands.add_parser("mcp", help="run the MCP server on stdin and stdout")
    commands.add_parser("lsp", help="run the language server on stdin and stdout")
    return root


class _Mode(Enum):
    """The form of the output (spec 000076, 000080)."""

    PRETTY = auto()
    RAW = auto()
    JSON = auto()


def _mode(args: argparse.Namespace) -> _Mode:
    """Return the form of the output.

    Args:
        args: The parsed command line.

    Returns:
        JSON with `--json`, the formatted output on a terminal without `--raw`, else plain text.
    """
    match bool(getattr(args, "json", False)), bool(getattr(args, "raw", False)):
        case True, _:
            return _Mode.JSON
        case False, False if sys.stdout.isatty():
            return _Mode.PRETTY
        case _:
            return _Mode.RAW


def _emit(
    mode: _Mode,
    raw: Callable[[], str],
    view: Callable[[], RenderableType],
    value: Callable[[], data.Json],
) -> int:
    """Print the formatted output, the plain output or the JSON.

    Args:
        mode: The form of the output.
        raw: The plain text.
        view: The formatted output.
        value: The data for JSON.

    Returns:
        The exit code 0.
    """
    match mode:
        case _Mode.PRETTY:
            console().print(view())
        case _Mode.RAW:
            text = raw()
            sys.stdout.write(text if text.endswith("\n") or not text else f"{text}\n")
        case _Mode.JSON:
            sys.stdout.write(data.dumps(value()))
    return 0


def _raw_changes(changed: tuple[tuple[Mark, str], ...]) -> str:
    """Return the changed files as plain text, one `<mark> <path>` on each line (spec 000077).

    Args:
        changed: The mark and the path of each change.

    Returns:
        The lines, each with a newline.
    """
    return "".join(f"{mark} {path}\n" for mark, path in changed)


def _check(
    write: bool,
    mode: _Mode,
    log: Mapping[Path, Mark],
    message: tuple[str, tuple[str, ...]] | None = None,
    root: Path | None = None,
) -> int:
    """Run the check and print the message, the report and the changed files.

    `install` writes the index and `AGENTS.md` first. `init`, `update` and `add` end with
    `install` and give their message and hints (spec 000066, 000067, 000068, 000083). The changed
    files come before the report, so that the report is at the end (spec 000077).

    Args:
        write: True to write the index and `AGENTS.md` first.
        mode: The form of the output.
        log: The changes of the command.
        message: The message and the hints of the command before the check, or None.
        root: The root of the project, or None to search from the current folder.

    Returns:
        The exit code: 1 when the check finds errors.
    """
    project = Project.open(root)
    count, errors, warnings = run(project, write=write)
    match shutil.which("git"):
        case None:
            sys.stderr.write(f"{NO_GIT}\n")
        case _:
            pass
    changed = lines(log, project.root)
    ends = {p.resolve() for p in log}
    arranged = (
        None
        if message is None
        else (message[0], repos_first(quiet_migrations(message[1], lambda p: p in ends)))
    )
    head = () if arranged is None else (_lines(*arranged),)
    checked = data.report(count, errors, warnings)
    problems = "".join(f"{e}\n" for e in (*errors, *warnings))
    end = f"{summary(count, errors, warnings)}\n"
    raw = "".join(f"{h}\n" for h in head) + _raw_changes(changed) + problems + end
    value = (
        {**checked, "changed": data.changed(changed)}
        if arranged is None
        else dict(data.result(arranged[0], arranged[1], checked, changed))
    )
    outcomes = () if arranged is None else (outcome(*arranged),)
    _emit(
        mode,
        lambda: raw,
        lambda: Group(*outcomes, file_list(changed), report(count, errors, warnings, project.root)),
        lambda: value,
    )
    return 1 if errors else 0


def _message(
    mode: _Mode, text: str, log: Mapping[Path, Mark], root: Path, hints: tuple[str, ...] = ()
) -> int:
    """Print the message of a command that changes files, its hints, and the changed files.

    Args:
        mode: The form of the output.
        text: The message.
        log: The changes of the command.
        root: The root of the project.
        hints: The hints.

    Returns:
        The exit code 0.
    """
    changed = lines(log, root)
    return _emit(
        mode,
        lambda: f"{_lines(text, hints)}\n{_raw_changes(changed)}",
        lambda: Group(outcome(text, hints), file_list(changed)),
        lambda: dict(data.result(text, hints, None, changed)),
    )


def _lines(text: str, hints: tuple[str, ...]) -> str:
    """Return a message with its hints below it.

    Args:
        text: The message.
        hints: The hints.

    Returns:
        The message and one hint on each line.
    """
    return "\n".join((text, *hints))


def _ask(args: argparse.Namespace, mode: _Mode) -> Ask:
    """Return the questions on a terminal, else the proposals (spec 000085).

    Args:
        args: The parsed command line.
        mode: The form of the output.

    Returns:
        The questions, or the proposals with `--yes`, with `--json` or without a terminal.
    """
    return asker(yes=bool(getattr(args, "yes", False)), json=mode is _Mode.JSON)


def _configure(project: Project, args: argparse.Namespace, mode: _Mode) -> str:
    """Change `spezi.toml` with the menu or with one key and its value (spec 000086).

    Args:
        project: The project.
        args: The parsed command line.
        mode: The form of the output.

    Returns:
        The message.

    Raises:
        KitError: Only a key without a value, or no terminal for the menu.
    """
    ask = _ask(args, mode)
    match args.key, args.value:
        case str() as key, str() as value:
            return set_value(project, key, value)
        case str(), None:
            raise KitError("usage: spezi configure [<key> <value>]")
        case _ if not ask.interactive:
            raise KitError("spezi configure needs a terminal, or a key and a value")
        case _:
            return "saved spezi.toml" if configure(project, ask) else "spezi.toml did not change"


def _configured(
    project: Project, args: argparse.Namespace, mode: _Mode
) -> tuple[str, tuple[str, ...]]:
    """Change `spezi.toml`, then run `install` (spec 000086, 000364).

    Args:
        project: The project.
        args: The parsed command line.
        mode: The form of the output.

    Returns:
        The message and the hints of `install`.
    """
    text = _configure(project, args, mode)
    return text, install(Project.open(project.root))


type _Outcome = tuple[tuple[str, ...], str, tuple[str, ...]]


def _update(project: Project, args: argparse.Namespace, ask: Ask) -> _Outcome:
    """Run `update` in a project, with its editor folders and `install`.

    Each hint comes once, also a migration that runs again in `install` (spec 000282).

    Args:
        project: The project.
        args: The parsed command line.
        ask: The questions.

    Returns:
        The direct upstreams of the command, the message and the hints.
    """
    done, ran, limits = update(project, args.repo, args.ref, ask, args.recursive)
    kit = {repo: commit for repo, commit, _ in done}.get(KIT_REPO)
    kit_hints = (
        (*update_hint(project.root, kit), *ide.refresh(Project.open(project.root))) if kit else ()
    )
    installed = install(Project.open(project.root), same=True)
    hints = tuple(
        dict.fromkeys((*(f"{MIGRATED}{d}" for d in ran), *limits, *kit_hints, *installed))
    )
    text = "\n".join(
        f"updated {repo} to {commit}" if new else f"{repo} is up to date at {commit}"
        for repo, commit, new in done
    )
    return tuple(repo for repo, _, _ in done), text, hints


def _add(project: Project, args: argparse.Namespace, ask: Ask) -> _Outcome:
    """Run `add` in a project, with `install`.

    Args:
        project: The project.
        args: The parsed command line.
        ask: The questions.

    Returns:
        The new direct upstream, the message and the hints.
    """
    name, commit, ran, limits = add(
        project, args.repo, args.ref, tuple(args.include), ask, args.recursive
    )
    hints = tuple(
        dict.fromkeys(
            (*(f"{MIGRATED}{d}" for d in ran), *limits, *install(Project.open(project.root)))
        )
    )
    return (name,), f"added {name} at {commit}", hints


def _stop_on_conflict(trial: Project) -> None:
    """Stop before `Run?` when the trial run gives two commits of one upstream (spec 000386).

    Args:
        trial: The project in the trial copy.

    Raises:
        KitError: Two direct upstreams name different commits of a transitive upstream.
    """
    found = conflicts(trial)
    if found:
        raise KitError(
            "; ".join(
                f"{name!r} has different commits in the {LOCK_NAME} of"
                f" {' and '.join(map(repr, directs))}"
                for name, directs in found.items()
            )
            + "; add a table for it to spezi.toml; no file changed (000181)"
        )


def _trial(
    mode: _Mode,
    log: Mapping[Path, Mark],
    project: Project,
    ask: Ask,
    command: Callable[[Project], _Outcome],
    *,
    nothing: bool,
) -> int:
    """Run a command in a temporary copy, show the changes, and take them after `Run?`.

    Spec 000349, 000350, 000351.

    Args:
        mode: The form of the output.
        log: The changes of the command.
        project: The project.
        ask: The questions.
        command: Runs the command in the copy.
        nothing: True to stop without `Run?` when the trial run changes no file.

    Returns:
        The exit code.

    Raises:
        CancelledError: The user answers no to `Run?`.
    """
    with trial_copy(project.root) as trial:
        with recording():
            direct, text, ran = command(Project.open(trial.root))
            run(Project.open(trial.root), write=True)
            changes = differences(project.root, trial)
            changed = {(trial.root / rel).resolve() for _, rel in changes}
            hints = quiet_migrations(ran, lambda p: p in changed)
        _stop_on_conflict(Project.open(trial.root))
        if nothing and not changes:
            return _message(
                mode,
                "nothing to update",
                log,
                project.root,
                tuple(h for h in hints if h.startswith("hint: ")),
            )
        ask.show(summary_lines(project, Project.open(trial.root), direct, changes))
        if not ask.confirm("Run?", True):
            raise CancelledError("cancelled; no file changed")
        apply(project.root, trial, changes)
    return _check(True, mode, log, (text, hints), project.root)


class _RestoredError(SpeziError):
    """A command stopped after it changed files and restored the project (spec 000362, 000364)."""


def _restoring[T](steps: Callable[[], T]) -> T:
    """Run the steps of a command, and restore the project when a step fails.

    Spec 000362, 000364. `remove` and `configure` use it too.

    Args:
        steps: The steps.

    Returns:
        The result of the steps.

    Raises:
        _RestoredError: A step failed. The project is as before.
    """
    try:
        with undoing():
            return steps()
    except CancelledError:
        raise
    except SpeziError as error:
        raise _RestoredError(f"{error}; no file changed") from error
    except OSError as error:
        raise _RestoredError(f"{_os_text(error)}; no file changed") from error


def _indexed[T](result: T, root: Path) -> T:
    """Write the index and `AGENTS.md` after a step, inside its restore (spec 000364).

    Args:
        result: The result of the step.
        root: The root of the project.

    Returns:
        The result of the step.
    """
    run(Project.open(root), write=True)
    return result


def init_project(root: Path, forge: Forge | None, ask: Ask) -> tuple[Project, tuple[str, ...]]:
    """Run `spezi init` and `spezi install` first in a temporary copy (spec 000367).

    After `Run?`, the changes go into the project. An error then restores it (spec 000362).

    Args:
        root: The root of the project.
        forge: The forge of `--forge`, or None.
        ask: The questions.

    Returns:
        The project and the hints.

    Raises:
        CancelledError: The user answers no to `Run?`.
    """
    with planned_init(root, forge, ask) as plan, trial_copy(root) as trial:
        hints = _restoring(lambda: _trial_init(trial.root, plan))
        changes = differences(root, trial)
        ask.show(init_summary(answer_rows(plan.start), Project.open(trial.root), KIT_REPO, changes))
        if not ask.confirm("Run?", True):
            raise CancelledError("cancelled; no file changed")
        _restoring(lambda: _take_init(root, trial, changes, plan.start))
    return Project.open(root), hints


def _trial_init(root: Path, plan: InitPlan) -> tuple[str, ...]:
    """Run `spezi init` and `spezi install` in the trial copy, without a record of the changes.

    Args:
        root: The root of the trial copy.
        plan: The plan of `init`.

    Returns:
        The hints.
    """
    with recording():
        write_init(root, plan)
        limits = tuple(
            hint
            for known in plan.start.added
            for hint in add(Project.open(root), known.repo, None, known.include, None, True)[3]
        )
        hints = (
            *plan.kept,
            *limits,
            *install(Project.open(root)),
            *init_hints(root, plan.commit),
        )
        run(Project.open(root), write=True)
    return hints


def _take_init(root: Path, trial: Trial, changes: tuple[Change, ...], start: Start) -> None:
    """Write the changes of the trial run of `init` into the project, and the login to git.

    Args:
        root: The root of the project.
        trial: The trial copy.
        changes: The changes of the copy.
        start: The answers.
    """
    apply(root, trial, changes)
    set_owner(root, start)


def _remove(project: Project, repo: str) -> tuple[str, tuple[str, ...]]:
    """Run `spezi remove` and `spezi install` (spec 000364).

    Args:
        project: The project.
        repo: The repository.

    Returns:
        The message and the hints.
    """
    text = f"removed {remove(project, repo)}"
    return text, install(Project.open(project.root))


def dispatch(args: argparse.Namespace) -> int:
    """Run one command and record the files it changes.

    Args:
        args: The parsed command line.

    Returns:
        The exit code.
    """
    show(spinning(args, sys.stderr.isatty()))
    with recording() as log:
        return _dispatch(args, _mode(args), log)


def spinning(args: argparse.Namespace, terminal: bool) -> bool:
    """Return True when the command shows the spinner for the network steps (spec 000380).

    Args:
        args: The parsed command line.
        terminal: True when stderr is a terminal.

    Returns:
        True on a terminal without `--raw` and without `--json`, and not for the servers `mcp`
        and `lsp`.
    """
    return (
        terminal
        and args.command not in ("mcp", "lsp")
        and not getattr(args, "raw", False)
        and not getattr(args, "json", False)
    )


def _dispatch(args: argparse.Namespace, mode: _Mode, log: Mapping[Path, Mark]) -> int:
    """Run one command.

    Args:
        args: The parsed command line.
        mode: The form of the output.
        log: The changes of the command, filled while it runs.

    Returns:
        The exit code.
    """
    command = _Command(args.command)
    match command:
        case _Command.CHECK:
            return _check(False, mode, log)
        case _Command.INSTALL:
            project = Project.open()
            hints = install(project)
            return _check(True, mode, log, ("installed", hints), project.root)
        case _Command.INIT:
            project, hints = init_project(
                Path(args.dir),
                None if args.forge is None else Forge(args.forge),
                _ask(args, mode),
            )
            text = f"installed the kit in {project.root}"
            return _check(True, mode, log, (text, hints), project.root)
        case _Command.UPDATE:
            project = Project.open()
            ask = _ask(args, mode)
            return _trial(
                mode,
                log,
                project,
                ask,
                lambda copy: _update(copy, args, ask),
                nothing=True,
            )
        case _Command.ADD:
            project = Project.open()
            ask = _ask(args, mode)
            return _trial(
                mode,
                log,
                project,
                ask,
                lambda copy: _add(copy, args, ask),
                nothing=False,
            )
        case _Command.CONFIGURE:
            project = Project.open()
            text, hints = _restoring(
                lambda: _indexed(_configured(project, args, mode), project.root)
            )
            return _check(True, mode, log, (text, hints), project.root)
        case _Command.REMOVE:
            project = Project.open()
            text, hints = _restoring(lambda: _indexed(_remove(project, args.repo), project.root))
            return _check(True, mode, log, (text, hints), project.root)
        case _Command.SETUP_IDE:
            project = Project.open()
            text, hints = ide.setup(project, ide.Editor(args.editor), _ask(args, mode))
            return _message(mode, text, log, project.root, hints)
        case _Command.NEW:
            project = Project.open()
            path = new(
                project, args.kind, args.path, args.name, args.title, args.owner, tuple(args.scope)
            )
            return _message(mode, path.relative_to(project.root).as_posix(), log, project.root)
        case _Command.RESOLVE:
            project = Project.open()
            spec = queries.find(project, args.id)
            path = queries.path_of(project, spec)
            return _emit(
                mode,
                lambda: path,
                lambda: Text(path, style="bold cyan"),
                lambda: data.rule(project, spec),
            )
        case _Command.SHOW:
            project = Project.open()
            path, text = queries.located(project, args.id)
            return _emit(
                mode, lambda: text, lambda: spec_text(text), lambda: data.text_at(path, text)
            )
        case _Command.LIST:
            project = Project.open()
            specs = queries.rules(project, args.kind)
            return _emit(
                mode,
                lambda: queries.listing(project, args.kind),
                lambda: table(specs),
                lambda: [data.rule(project, s) for s in specs],
            )
        case _Command.SEARCH:
            project = Project.open()
            found = queries.matches(project, args.text)
            return _emit(
                mode,
                lambda: queries.search(project, args.text),
                lambda: table(found),
                lambda: [data.rule(project, s) for s in found],
            )
        case _Command.MCP:
            from spezi.servers import mcp_server

            return mcp_server.serve()
        case _Command.LSP:
            from spezi.servers import lsp

            return lsp.serve()


def main() -> None:
    """Run the command line and exit with its code.

    A command that stops prints `spezi: <error>` to stderr, or with `--json` the object
    `{"error": "<error>"}` to stdout (spec 000080), also for an error of the system
    (spec 000366). The exit code is then 1, 2 for `add` without a repository and without a
    terminal (spec 000317), or 130 after Ctrl+C (spec 000365). Git never asks for a user name
    or a password (spec 000384).
    """
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    for stream in (sys.stdout, sys.stderr):
        match stream:
            case io.TextIOWrapper():
                stream.reconfigure(errors="replace")
            case _:
                pass
    try:
        args = _parsed(parser())
    except _UsageError as error:
        sys.stdout.write(data.dumps({"error": str(error)}))
        sys.exit(1)
    try:
        sys.exit(dispatch(args))
    except NoRepoError as error:
        _stop(args, str(error), 2)
    except SpeziError as error:
        _stop(args, str(error), 1)
    except OSError as error:
        _stop(args, _os_text(error), 1)
    except KeyboardInterrupt:
        _stop(args, "interrupted", 130)


def _parsed(root: argparse.ArgumentParser) -> argparse.Namespace:
    """Parse the command line, with `--raw` and `--json` before or after the command.

    Spec 000080.

    Args:
        root: The parser.

    Returns:
        The arguments.
    """
    args = root.parse_args()
    match args.command in ("mcp", "lsp") and (args.raw or args.json), args.raw and args.json:
        case True, _:
            root.error(f"{args.command} takes no --raw and no --json")
        case _, True:
            root.error("--raw and --json exclude each other")
        case _:
            pass
    return args


def _os_text(error: OSError) -> str:
    """Return the line of an error of the system: the path, when there is one, and the cause.

    Spec 000366.

    Args:
        error: The error.

    Returns:
        `<path>: <cause>`, or only `<cause>` without a path.
    """
    cause = error.strerror or str(error)
    return cause if error.filename is None else f"{error.filename}: {cause}"


def _readable(text: str) -> str:
    """Write the rules of an error in the form that the project can read (spec 000403).

    Args:
        text: The error.

    Returns:
        The error. Outside a project it does not change.
    """
    try:
        project = Project.open()
        return cite(text, project.config.repo, kit_numbers(project.load_upstream()))
    except (SpeziError, OSError):
        return text


def _stop(args: argparse.Namespace, text: str, code: int) -> NoReturn:
    """Print the error of a command that stops, and exit (spec 000080, 000365, 000382).

    On a terminal, without `--raw` and `--json`, the error is a block with the message first.

    Args:
        args: The parsed command line.
        text: The error.
        code: The exit code.
    """
    text = _readable(text)
    match _mode(args), sys.stderr.isatty():
        case _Mode.JSON, _:
            sys.stdout.write(data.dumps({"error": text}))
        case _Mode.RAW, _ if getattr(args, "raw", False):
            sys.stderr.write(f"spezi: {text}\n")
        case _, True:
            Console(stderr=True, highlight=False, soft_wrap=True).print(
                problem(text, Path.cwd(), warning=False), markup=False
            )
        case _:
            sys.stderr.write(f"spezi: {text}\n")
    sys.exit(code)
