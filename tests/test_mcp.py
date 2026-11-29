"""Tests of the MCP server (spec 000359)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from spezi import mcp_server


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
