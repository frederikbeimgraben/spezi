"""Tests of the spinner for the network steps of git (spec 000380)."""

from __future__ import annotations

import argparse
import io
import time

import pytest

from spezi import cli
from spezi.setup import kit
from spezi.ui.spinner import ASCII_FRAMES, ERASE, UNICODE_FRAMES, fit, frames, show, step


class _Utf8(io.StringIO):
    """A text stream with the encoding UTF-8."""

    @property
    def encoding(self) -> str:  # type: ignore[override]
        """Return UTF-8."""
        return "utf-8"


def test_the_frames_are_braille_with_utf8_and_ascii_without() -> None:
    """The braille frames take 80 ms each, the ASCII frames 130 ms each."""
    assert frames(_Utf8()) == (UNICODE_FRAMES, 0.08)
    assert frames(io.StringIO()) == (ASCII_FRAMES, 0.13)
    assert UNICODE_FRAMES == ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    assert ASCII_FRAMES == ("-", "\\", "|", "/")


def test_a_long_step_shows_the_text_and_erases_the_line() -> None:
    """After 200 ms the line `<frame> <text>` shows, and the end of the step erases it."""
    stream = _Utf8()
    show(True)
    try:
        with step("fetching example.com/team/rules v1.0", stream):
            time.sleep(0.45)
    finally:
        show(False)
    written = stream.getvalue()
    assert written.startswith(f"{ERASE}⠋ fetching example.com/team/rules v1.0")
    assert f"{ERASE}⠙ fetching" in written
    assert written.endswith(ERASE)


def test_a_wide_text_ends_with_an_ellipsis(monkeypatch: pytest.MonkeyPatch) -> None:
    """A text wider than the terminal is cut, and the line ends with `…` or `...`."""
    monkeypatch.setenv("COLUMNS", "20")
    stream = _Utf8()
    show(True)
    try:
        with step("fetching example.com/team/rules v1.0", stream):
            time.sleep(0.3)
    finally:
        show(False)
    first = stream.getvalue().split(ERASE)[1]
    assert first == "⠋ fetching example…"
    assert len(first) == 19
    assert fit("fetching example.com", 12, utf8=False) == "fetchi..."
    assert fit("short", 20, utf8=True) == "short"


def test_a_short_step_shows_nothing() -> None:
    """A step shorter than 200 ms writes nothing."""
    stream = io.StringIO()
    show(True)
    try:
        with step("reading the tags of example.com/team/rules", stream):
            pass
    finally:
        show(False)
    assert stream.getvalue() == ""


def test_a_command_without_the_spinner_writes_nothing() -> None:
    """With the spinner off, a long step writes nothing."""
    stream = io.StringIO()
    with step("fetching example.com/team/rules v1.0", stream):
        time.sleep(0.3)
    assert stream.getvalue() == ""


@pytest.mark.parametrize(
    ("argv", "terminal", "on"),
    [
        (["check"], True, True),
        (["check"], False, False),
        (["check", "--raw"], True, False),
        (["check", "--json"], True, False),
        (["update", "-y"], True, True),
        (["mcp"], True, False),
    ],
)
def test_the_spinner_shows_only_on_a_terminal_without_raw_and_json(
    argv: list[str], terminal: bool, on: bool
) -> None:
    """Only a terminal on stderr without `--raw` and `--json` gets the spinner."""
    args: argparse.Namespace = cli.parser().parse_args(argv)
    assert cli.spinning(args, terminal) is on


def _no_command(*_args: str) -> str:
    """Stand in for a git command that ends at once."""
    return ""


def test_the_spinner_stops_before_the_history_of_the_kit_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After the fetch of the history of the kit, no spinner writes over a question."""
    stream = _Utf8()
    monkeypatch.setattr(kit, "run_command", _no_command)
    monkeypatch.setattr("sys.stderr", stream)
    show(True)
    try:
        with kit.lazy_history() as history:
            history()
            time.sleep(0.45)
    finally:
        show(False)
    assert stream.getvalue() == ""
