"""The questions of `init`, `add`, `update` and `configure` (spec 000085).

On a terminal the commands ask with questionary. Without a terminal, with `--yes` or with
`--json`, each question takes its proposal, and a question with a risk stops the command.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from typing import Protocol
from unittest.mock import patch

import questionary
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent, merge_key_bindings
from prompt_toolkit.keys import Keys

from spezi.errors import SpeziError
from spezi.ui.view import console


class CancelledError(SpeziError):
    """The user ended a command without a change."""


class StopError(SpeziError):
    """A question with a risk has no answer without a terminal."""


type Check = Callable[[str], str | None]


class Ask(Protocol):
    """Ask the user, or take the proposals."""

    @property
    def interactive(self) -> bool:
        """Return True when the user answers the questions."""
        ...

    def show(self, text: str) -> None:
        """Show a text, for example a summary or a diff.

        Args:
            text: The text.
        """
        ...

    def select(
        self,
        message: str,
        choices: tuple[str, ...],
        default: str | None,
        disabled: tuple[str, ...] = (),
    ) -> str:
        """Return one of the choices.

        Args:
            message: The question.
            choices: The choices.
            default: The proposal, or None when there is none.
            disabled: The choices with the mark `(added)` that the user cannot take.
        """
        ...

    def checkbox(self, message: str, choices: tuple[tuple[str, bool], ...]) -> tuple[str, ...]:
        """Return the checked choices.

        Args:
            message: The question.
            choices: Each choice and True when it is checked at the start.
        """
        ...

    def confirm(self, message: str, default: bool, risk: str | None = None) -> bool:
        """Return the answer to a yes-or-no question.

        Args:
            message: The question.
            default: The proposal.
            risk: Why the question has a risk, or None. Without a terminal it stops the command.
        """
        ...

    def text(self, message: str, default: str, check: Check | None = None) -> str:
        """Return a text.

        Args:
            message: The question.
            default: The proposal.
            check: Returns an error for a bad text, else None.
        """
        ...


def _validator(check: Check) -> Callable[[str], str | bool]:
    """Return the check of a text in the form of questionary.

    Args:
        check: Returns an error for a bad text, else None.

    Returns:
        The error, or True for a good text.
    """
    return lambda text: check(text) or True


class _Question[T](Protocol):
    """A question of questionary."""

    def unsafe_ask(self) -> T | None:
        """Ask the question.

        Returns:
            The answer, or None. Ctrl+C raises KeyboardInterrupt, without a text of questionary.
        """


def _encodes(text: str) -> bool:
    """Return True when stdout can write each character of a text.

    Args:
        text: The text.

    Returns:
        True when the character set of stdout has each character.
    """
    encoding = sys.stdout.encoding or "utf-8"
    return text.encode(encoding, "replace").decode(encoding) == text


def checklist_marks() -> AbstractContextManager[object]:
    """Return the marks of a checklist for the character set of stdout (spec 000390).

    Returns:
        Nothing to change with UTF-8, else `[x]` and `[ ]` in place of the two circles.
    """
    return (
        nullcontext()
        if _encodes("\u25cf\u25cb")
        else patch.multiple(
            "questionary.prompts.common", INDICATOR_SELECTED="[x]", INDICATOR_UNSELECTED="[ ]"
        )
    )


def _answer[T](question: _Question[T]) -> T:
    """Ask a question of questionary, and stop after Ctrl+C or Ctrl+D (spec 000315).

    Args:
        question: The question.

    Returns:
        The answer.

    Raises:
        CancelledError: The user pressed Ctrl+C or Ctrl+D.
    """
    if isinstance(question, questionary.Question):
        _stop_on_ctrl_d(question)
    try:
        value = question.unsafe_ask()
    except (EOFError, KeyboardInterrupt):
        value = None
    if value is None:
        raise CancelledError("cancelled; no file changed")
    return value


def _stop_on_ctrl_d(question: questionary.Question) -> None:
    """Let Ctrl+D end each kind of question as at an empty text (spec 000315).

    questionary binds Ctrl+D only in an empty text and in a yes-or-no question.

    Args:
        question: The question.
    """
    bindings = KeyBindings()
    bindings.add(Keys.ControlD, eager=True)(_end_of_input)
    app = question.application
    app.key_bindings = merge_key_bindings([app.key_bindings or KeyBindings(), bindings])


def _end_of_input(event: KeyPressEvent) -> None:
    """End the question with `EOFError`.

    Args:
        event: The key press.
    """
    event.app.exit(exception=EOFError(), style="class:aborting")


@dataclass(frozen=True, slots=True)
class _Questions:
    """Ask the user on the terminal with questionary."""

    @property
    def interactive(self) -> bool:
        """Return True."""
        return True

    def show(self, text: str) -> None:
        """Print a text.

        Args:
            text: The text.
        """
        console().print(text, markup=False, highlight=False)

    def select(
        self,
        message: str,
        choices: tuple[str, ...],
        default: str | None,
        disabled: tuple[str, ...] = (),
    ) -> str:
        """Ask for one of the choices.

        Args:
            message: The question.
            choices: The choices.
            default: The proposal, or None.
            disabled: The choices with the mark `(added)` that the user cannot take.

        Returns:
            The choice.
        """
        items = [
            questionary.Choice(c, disabled="added" if c in disabled else None) for c in choices
        ]
        proposal = default if default in choices else None
        return _answer(questionary.select(message, choices=items, default=proposal))

    def checkbox(self, message: str, choices: tuple[tuple[str, bool], ...]) -> tuple[str, ...]:
        """Ask for the checked choices.

        Args:
            message: The question.
            choices: Each choice and True when it is checked at the start.

        Returns:
            The checked choices.
        """
        with checklist_marks():
            return tuple(
                _answer(
                    questionary.checkbox(
                        message,
                        choices=[questionary.Choice(name, checked=on) for name, on in choices],
                    )
                )
            )

    def confirm(self, message: str, default: bool, risk: str | None = None) -> bool:
        """Ask a yes-or-no question.

        Args:
            message: The question.
            default: The proposal.
            risk: Why the question has a risk, or None.

        Returns:
            The answer.
        """
        return _answer(questionary.confirm(message, default=default))

    def text(self, message: str, default: str, check: Check | None = None) -> str:
        """Ask for a text.

        Args:
            message: The question.
            default: The proposal.
            check: Returns an error for a bad text, else None.

        Returns:
            The text.
        """
        return _answer(
            questionary.text(
                message,
                default=default,
                validate=_validator(check) if check else None,
            )
        )


@dataclass(frozen=True, slots=True)
class Proposals:
    """Take the proposal of each question, and stop at a question with a risk."""

    @property
    def interactive(self) -> bool:
        """Return False."""
        return False

    def show(self, text: str) -> None:
        """Show nothing.

        Args:
            text: The text.
        """

    def select(
        self,
        message: str,
        choices: tuple[str, ...],
        default: str | None,
        disabled: tuple[str, ...] = (),
    ) -> str:
        """Return the proposal.

        Args:
            message: The question.
            choices: The choices.
            default: The proposal, or None.
            disabled: The choices that the user cannot take.

        Returns:
            The proposal.

        Raises:
            StopError: The question has no proposal.
        """
        if default is None:
            raise StopError(f"{message.rstrip('?')}: no proposal; give the value as an argument")
        return default

    def checkbox(self, message: str, choices: tuple[tuple[str, bool], ...]) -> tuple[str, ...]:
        """Return the choices that are checked at the start.

        Args:
            message: The question.
            choices: Each choice and True when it is checked at the start.

        Returns:
            The checked choices.
        """
        return tuple(name for name, on in choices if on)

    def confirm(self, message: str, default: bool, risk: str | None = None) -> bool:
        """Return the proposal, or stop for a question with a risk.

        Args:
            message: The question.
            default: The proposal.
            risk: Why the question has a risk, or None.

        Returns:
            The proposal.

        Raises:
            StopError: The question has a risk.
        """
        if risk is not None:
            raise StopError(f"{risk}; run the command on a terminal without --yes")
        return default

    def text(self, message: str, default: str, check: Check | None = None) -> str:
        """Return the proposal.

        Args:
            message: The question.
            default: The proposal.
            check: Returns an error for a bad text, else None.

        Returns:
            The proposal.

        Raises:
            StopError: The proposal is not valid.
        """
        error = check(default) if check else None
        if error is not None:
            raise StopError(f"{message.rstrip('?')}: {error}")
        return default


def asker(*, yes: bool, json: bool) -> Ask:
    """Return the questions on a terminal, else the proposals.

    Args:
        yes: True for `--yes`.
        json: True for `--json`.

    Returns:
        The questions when stdin and stdout are a terminal and neither flag is given.
    """
    terminal = sys.stdin.isatty() and sys.stdout.isatty()
    return _Questions() if terminal and not yes and not json else Proposals()
