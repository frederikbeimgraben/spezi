"""The spinner that shows each network step of git on stderr (spec 000380)."""

from __future__ import annotations

import os
import shutil
import sys
import threading
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from itertools import cycle
from typing import TextIO

UNICODE_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
"""The frames on a terminal with UTF-8, one each 80 ms."""

ASCII_FRAMES = ("-", "\\", "|", "/")
"""The frames on a terminal without UTF-8, one each 130 ms."""

_DELAY = 0.2
"""The time in seconds before the first frame."""

ERASE = "\r\x1b[2K"
"""Moves to the start of the line and erases it."""

_ON: ContextVar[bool] = ContextVar("spinner", default=False)
"""True when the command shows the spinner."""

_SCREEN = threading.Lock()
"""Lets only one thread write to the terminal at a time."""


def frames(stream: TextIO) -> tuple[tuple[str, ...], float]:
    """Return the frames and the time of one frame for a stream.

    Args:
        stream: The stream.

    Returns:
        The braille frames and 80 ms with UTF-8, else the ASCII frames and 130 ms.
    """
    return (UNICODE_FRAMES, 0.08) if _utf8(stream) else (ASCII_FRAMES, 0.13)


def _utf8(stream: TextIO) -> bool:
    """Return True when a stream writes UTF-8.

    Args:
        stream: The stream.

    Returns:
        True for UTF-8.
    """
    return (getattr(stream, "encoding", None) or "").lower().replace("-", "") == "utf8"


def _width(stream: TextIO) -> int:
    """Return the width of the terminal of a stream, else the width that `COLUMNS` gives.

    Args:
        stream: The stream.

    Returns:
        The number of columns.
    """
    try:
        return os.get_terminal_size(stream.fileno()).columns
    except (OSError, ValueError):
        return shutil.get_terminal_size().columns


def fit(text: str, width: int, utf8: bool) -> str:
    """Cut a text so that the line `<frame> <text>` is shorter than the width (spec 000380).

    Args:
        text: The text of the step.
        width: The width of the terminal.
        utf8: True when the stream writes UTF-8.

    Returns:
        The text, or its start with `…` (UTF-8) or `...` at the end.
    """
    room = max(width - 3, 0)
    end = "…" if utf8 else "..."
    return text if len(text) <= room else text[: max(room - len(end), 0)] + end


def show(on: bool) -> None:
    """Switch the spinner on or off for the command.

    Args:
        on: True when stderr is a terminal and the command has no `--raw` and no `--json`.
    """
    _ON.set(on)


def _spin(stream: TextIO, text: str, stop: threading.Event) -> None:
    """Write the frames and the text to one line until the step ends, then erase the line.

    Args:
        stream: The stream.
        text: The text of the step.
        stop: Set when the step ends.
    """
    shown, interval = frames(stream)
    started = not stop.wait(_DELAY)
    turn = cycle(shown)
    while started and not stop.is_set():
        with _SCREEN:
            line = fit(text, _width(stream), _utf8(stream))
            stream.write(f"{ERASE}{next(turn)} {line}")
            stream.flush()
        stop.wait(interval)
    if started:
        with _SCREEN:
            stream.write(ERASE)
            stream.flush()


@contextmanager
def step(text: str, stream: TextIO | None = None) -> Generator[None]:
    """Show the spinner and the text of a step while the step runs (spec 000380).

    Args:
        text: The text of the step, for example `fetching <repo> <ref>`.
        stream: The stream, or None for stderr.

    Yields:
        Nothing.
    """
    if not _ON.get():
        yield
        return
    stop = threading.Event()
    worker = threading.Thread(target=_spin, args=(stream or sys.stderr, text, stop), daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
