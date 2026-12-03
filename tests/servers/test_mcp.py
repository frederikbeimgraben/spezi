"""Tests of the MCP server (spec 000359, 000394, 000395)."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import cast

import pytest
from conftest import Kit
from mcp_types import CallToolResult, TextContent

from spezi.servers import mcp_server
from spezi.version import package_version


def test_writing_tools_run_one_at_a_time(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two writing tools that come at the same time run one after the other."""
    monkeypatch.chdir(project)
    running: list[int] = []
    most: list[int] = [0]

    def slow(_: object) -> tuple[str, ...]:
        """Stand in for `spezi install` and count the runs at the same time.

        Returns:
            No hints.
        """
        running.append(1)
        most[0] = max(most[0], len(running))
        time.sleep(0.3)
        running.pop()
        return ()

    monkeypatch.setattr(mcp_server, "install_project", slow)
    calls = tuple(threading.Thread(target=mcp_server.install) for _ in range(3))
    for call in calls:
        call.start()
    for call in calls:
        call.join()
    assert most[0] == 1


def test_a_tool_gives_the_error_of_the_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error of the command reaches the agent with its text (spec 000233)."""
    monkeypatch.chdir(tmp_path)
    result = asyncio.run(mcp_server.server.call_tool("check", {}))
    assert isinstance(result, CallToolResult)
    assert result.is_error
    assert [c.text for c in result.content if isinstance(c, TextContent)] == [
        "spezi: no spezi.toml here or above; run spezi init"
    ]


def _answers(kit: Kit, lines: tuple[str, ...], last: int, cwd: Path) -> list[dict[str, object]]:
    """Send lines to `spezi mcp` and return its answers up to the answer to one request.

    Args:
        kit: The kit.
        lines: The lines for stdin.
        last: The ID of the request whose answer is the last one to read.
        cwd: The folder to run in.

    Returns:
        The answers.
    """
    with subprocess.Popen(
        [sys.executable, "-m", "spezi", "mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        cwd=cwd,
        env=dict(kit.env),
    ) as process:
        assert process.stdin is not None
        assert process.stdout is not None
        process.stdin.write("".join(f"{line}\n" for line in lines))
        process.stdin.flush()
        answers: list[dict[str, object]] = []
        while not answers or answers[-1].get("id") != last:
            answers.append(json.loads(process.stdout.readline()))
        process.stdin.close()
        process.wait(timeout=60)
    return answers


_INITIALIZE = json.dumps(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    }
)


def test_a_line_that_is_not_a_message_gets_an_error(kit: Kit, tmp_path: Path) -> None:
    """A line that is not JSON gets -32700, and JSON that is not a message gets -32600."""
    ping = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    answers = _answers(kit, (_INITIALIZE, "{broken", '{"a": 1}', ping), 2, tmp_path)
    errors = [a["error"] for a in answers if "error" in a and a["id"] is None]
    assert errors == [
        {"code": -32700, "message": "Parse error"},
        {"code": -32600, "message": "Invalid Request"},
    ]
    assert {"jsonrpc": "2.0", "id": 2, "result": {}} in answers


def test_the_server_gives_the_version_of_the_package(kit: Kit, tmp_path: Path) -> None:
    """The answer to `initialize` has the version of the package (spec 000395)."""
    answers = _answers(kit, (_INITIALIZE,), 1, tmp_path)
    result = answers[0]["result"]
    assert isinstance(result, dict)
    assert cast("dict[str, object]", result)["serverInfo"] == {
        "name": "spezi",
        "version": package_version(),
    }


def _text(result: object) -> str:
    """Return the text of the answer of a tool.

    Args:
        result: The value that `call_tool` gives.

    Returns:
        The text of each part, joined.
    """
    content = cast("list[object]", getattr(result, "content", []))
    return "".join(str(getattr(part, "text", "")) for part in content)


def test_the_tool_new_takes_the_scope_as_a_list(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tool `new` takes `scope` as a list of paths, and each path goes to the spec."""
    monkeypatch.chdir(project)
    for name in ("src", "lib"):
        (project / name).mkdir()
    made = asyncio.run(
        mcp_server.server.call_tool(
            "new",
            {
                "kind": "F",
                "path": "app/login",
                "name": "sign-in",
                "title": "Sign in",
                "scope": ["src", "lib"],
                "owner": "someone",
            },
        )
    )
    path = "specs/requirements/functional/app/login/000001_sign-in.md"
    assert _text(made).startswith(f"{path}\nA {path}\n")
    assert "scope:\n  - src\n  - lib\n" in (project / path).read_text(encoding="utf-8")


def test_the_tool_list_takes_an_optional_kind(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tool `list` gives each rule without `kind`, and only the rules of a given kind."""
    monkeypatch.chdir(project)
    every = _text(asyncio.run(mcp_server.server.call_tool("list", {})))
    agents = _text(asyncio.run(mcp_server.server.call_tool("list", {"kind": "A"})))
    assert "W\tgithub.com/frederikbeimgraben/spezi:000001" in every
    assert "A\tgithub.com/frederikbeimgraben/spezi:" in agents
    assert "W\tgithub.com/frederikbeimgraben/spezi:000001" not in agents


def test_show_and_resolve_take_an_id_as_the_commands(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tools `show` and `resolve` take `id`, as `spezi show <id>` (spec 000233)."""
    monkeypatch.chdir(project)
    tools = {t.name: t for t in asyncio.run(mcp_server.server.list_tools())}
    for name in ("show", "resolve"):
        assert tools[name].input_schema["required"] == ["id"]
    rule = "github.com/frederikbeimgraben/spezi:000001"
    shown = _text(asyncio.run(mcp_server.server.call_tool("show", {"id": rule})))
    assert "# A spec wins over other guidance" in shown
    path = _text(asyncio.run(mcp_server.server.call_tool("resolve", {"id": rule})))
    assert path.strip().endswith("000001_precedence.md")


def test_the_tool_configure_takes_a_key_and_a_value(
    kit: Kit, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tool `configure` sets one key of `spezi.toml`, as the command does."""
    monkeypatch.chdir(project)
    for name, value in kit.env.items():
        monkeypatch.setenv(name, value)
    done = _text(
        asyncio.run(
            mcp_server.server.call_tool("configure", {"key": "max_elements", "value": "30"})
        )
    )
    assert "max_elements" in done
    assert "max_elements = 30\n" in (project / "spezi.toml").read_text(encoding="utf-8")


def test_the_tool_install_starts_with_installed(
    kit: Kit, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tool `install` gives the line `installed` first, as the command does (spec 000233)."""
    monkeypatch.chdir(project)
    for name, value in kit.env.items():
        monkeypatch.setenv(name, value)
    done = _text(asyncio.run(mcp_server.server.call_tool("install", {})))
    assert done.startswith("installed\n")
