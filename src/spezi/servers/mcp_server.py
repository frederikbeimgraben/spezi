"""The MCP server `spezi` in stdio mode. Only `install`, `new`, `configure` and `remove` write."""

from __future__ import annotations

import functools
import threading
from collections.abc import Callable

import anyio
import mcp_types as types
from anyio.streams.memory import MemoryObjectSendStream
from mcp.server.mcpserver import MCPServer
from mcp.server.stdio import stdio_server
from mcp.shared._stream_protocols import ReadStream, WriteStream
from mcp.shared.message import SessionMessage
from pydantic import ValidationError

from spezi.changes import lines, recording
from spezi.commands import queries
from spezi.commands.configure import set_value
from spezi.commands.new import new as new_spec
from spezi.errors import SpeziError
from spezi.setup.install import install as install_project
from spezi.setup.kit import remove as remove_repo
from spezi.specs.project import Project
from spezi.version import package_version


def _error_of(error: ValidationError) -> types.ErrorData:
    """Return the JSON-RPC error of a line that is not a message (spec 000394).

    Args:
        error: The error of the line.

    Returns:
        -32700 for a line that is not JSON, else -32600.
    """
    return (
        types.ErrorData(code=types.PARSE_ERROR, message="Parse error")
        if any(item["type"] == "json_invalid" for item in error.errors())
        else types.ErrorData(code=types.INVALID_REQUEST, message="Invalid Request")
    )


async def _answer_bad_lines(
    lines: ReadStream[SessionMessage | Exception],
    messages: MemoryObjectSendStream[SessionMessage | Exception],
    answers: WriteStream[SessionMessage],
) -> None:
    """Give the messages to the server, and answer each line that is not a message.

    Args:
        lines: The messages and errors of the lines of stdin.
        messages: The messages for the server.
        answers: The messages to the client.
    """
    async with messages:
        async for item in lines:
            match item:
                case ValidationError() as error:
                    await answers.send(
                        SessionMessage(
                            types.JSONRPCError(jsonrpc="2.0", id=None, error=_error_of(error))
                        )
                    )
                case _:
                    await messages.send(item)


class _Server(MCPServer):
    """The MCP server that answers a line that is not a JSON-RPC message."""

    async def run_stdio_async(self) -> None:
        """Run the server on stdin and stdout."""
        async with stdio_server() as (lines, answers):
            messages, inbox = anyio.create_memory_object_stream[SessionMessage | Exception](0)
            async with anyio.create_task_group() as group:
                group.start_soon(_answer_bad_lines, lines, messages, answers)
                await self._lowlevel_server.run(
                    inbox, answers, self._lowlevel_server.create_initialization_options()
                )


server = _Server("spezi", version=package_version())
_WRITE = threading.Lock()
"""Lets one writing tool run at a time (spec 000359)."""


_OPTIONS = (("--scope <path>", "scope"), ("--owner", "owner"))
"""The options of the command line and the arguments of the tools with the same meaning."""


def _tool_text(error: str) -> str:
    """Return the text of an error as the command shows it, with the names of the tool.

    Args:
        error: The error.

    Returns:
        `spezi: <error>`, with the name of an argument in place of an option.
    """
    return "spezi: " + functools.reduce(lambda t, o: t.replace(*o), _OPTIONS, error)


def _plain[**P](tool: Callable[P, str]) -> Callable[P, str | types.CallToolResult]:
    """Give the text of an error of the command to the agent (spec 000233).

    Args:
        tool: The function of the tool.

    Returns:
        The function, which returns the error of a `SpeziError` or an `OSError` as a result with
        `isError`, in the form of the command.
    """

    @functools.wraps(tool)
    def run(*args: P.args, **kwargs: P.kwargs) -> str | types.CallToolResult:
        """Run the tool.

        Returns:
            The result of the tool, or the error.
        """
        try:
            return tool(*args, **kwargs)
        except (SpeziError, OSError) as error:
            text = types.TextContent(type="text", text=_tool_text(str(error)))
            return types.CallToolResult(content=[text], is_error=True)

    return run


@server.tool()
@_plain
def check() -> str:
    """Check the specs of the project and return the report. The tool writes nothing."""
    return queries.check(Project.open())[1]


def _installed(project: Project, head: Callable[[], tuple[str, ...]]) -> str:
    """Run a change and `spezi install`; return the messages, the hints, the files and the report.

    Args:
        project: The project.
        head: Makes the change before `install` and returns its messages.

    Returns:
        The text, with the report of the check at the end (spec 000077).
    """
    with _WRITE, recording() as log:
        messages = head()
        hints = install_project(Project.open(project.root))
        _, report = queries.check(Project.open(project.root), write=True)
        files = "".join(f"{mark} {file}\n" for mark, file in lines(log, project.root))
    return "".join(f"{h}\n" for h in (*messages, *hints)) + files + report


@server.tool()
@_plain
def install() -> str:
    """Load the copies, write each missing file, the index and AGENTS.md, then check.

    Returns the line `installed`, the hints, the changed files as `<mark> <path>` lines and the
    report of the check.
    """
    return _installed(Project.open(), lambda: ("installed",))


@server.tool()
@_plain
def configure(key: str, value: str) -> str:
    """Set one key of spezi.toml, then run install. Returns the changed files and the report.

    Args:
        key: repo, forge, base_ref, code_dirs, code_suffixes, max_elements, ste, own or
            features.<switch>.
        value: The plain value, for example false, 25, origin/main or src,lib.
    """
    project = Project.open()
    return _installed(project, lambda: (set_value(project, key, value),))


@server.tool()
@_plain
def remove(repo: str) -> str:
    """Remove the copy of a repository from spezi.toml, spezi.lock and specs/.upstream/.

    Args:
        repo: The full name of the repository. The kit cannot be removed.
    """
    project = Project.open()
    return _installed(project, lambda: (f"removed {remove_repo(project, repo)}",))


@server.tool()
@_plain
def resolve(id: str) -> str:
    """Return the path of a rule, for example for 000012 or github.com/o/r:000012.

    Args:
        id: The short form, as `spezi resolve <id>` (spec 000233).
    """
    return queries.resolve(Project.open(), id)


@server.tool()
@_plain
def show(id: str) -> str:
    """Return the full text of a spec.

    Args:
        id: The short form, as `spezi show <id>` (spec 000233).
    """
    return queries.show(Project.open(), id)


@server.tool(name="list")
@_plain
def list_specs(kind: str | None = None) -> str:
    """Return one line per rule of the project and of the copies: kind, ID, status, title.

    Args:
        kind: Only the rules of this kind, as kind name or kind letter.
    """
    return queries.listing(Project.open(), kind)


@server.tool()
@_plain
def search(text: str) -> str:
    """Return the rules whose title or text holds a text, without case.

    Args:
        text: The text to find.
    """
    return queries.search(Project.open(), text)


@server.tool()
@_plain
def new(
    kind: str, path: str, name: str, title: str, scope: list[str], owner: str | None = None
) -> str:
    """Create a new spec from its template; return its path and the created file as `A <path>`.

    Args:
        kind: The kind name or letter, for example convention or C.
        path: The area and the topic, as <area>/<topic>.
        name: The short name of the file, in kebab case.
        title: The title of the rule.
        scope: The paths of the rule, from the root of the project. At least one.
        owner: The login of the owner. Without it, git config <forge>.user.
    """
    project = Project.open()
    with _WRITE, recording() as log:
        made = new_spec(project, kind, path, name, title, owner, tuple(scope))
        files = "".join(f"{mark} {file}\n" for mark, file in lines(log, project.root))
    return f"{made.relative_to(project.root).as_posix()}\n{files}"


def serve() -> int:
    """Run the server on stdin and stdout.

    Returns:
        The exit code 0 after the client closed the connection.
    """
    server.run("stdio")
    return 0
