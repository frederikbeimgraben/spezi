"""Check the rules of ASD-STE100 in the text of a spec (spec 000093).

The check reads the prose of the body: paragraphs, list items and table cells. It finds sentences
with more than 25 words, possible passive voice, two verbs of one group of synonyms and more
than one instruction in a sentence. Each finding is a warning.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache, reduce
from importlib import resources

_MAX_WORDS = 25
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING = re.compile(r"^\s{0,3}#")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|[0-9]{1,9}[.)])\s+")
INLINE_CODE = re.compile(r"`+[^`]*`+")
_LINK_TARGET = re.compile(r"\]\([^)]*\)")
_HTML = re.compile(r"<!--.*?-->|<[A-Za-z][A-Za-z0-9+.-]*:[^<>\s]*>")
_TOKEN = re.compile(r"\S+")
_WORD_CHAR = re.compile(r"[^\W_]")
_SENTENCE_END = re.compile(r"[.!?][\"'”’)\]*_]*$")
_OPENERS = "\"'“‘([*_"
_DOTTED = re.compile(r"(?:[a-z]\.){2,}", re.IGNORECASE)
_SIGNAL = re.compile(r"\b(?:must(?:\s+not)?|do\s+not|never|shall)\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class _Finding:
    """One warning of the check.

    Attributes:
        line: The line in the body where the sentence starts, from 1.
        message: The text, with the rule number at the end.
    """

    line: int
    message: str


@dataclass(frozen=True, slots=True)
class _Piece:
    """One line of a text, with its line in the body.

    Attributes:
        line: The line in the body, from 1.
        text: The prose of the line, with code and link targets masked.
    """

    line: int
    text: str


@dataclass(frozen=True, slots=True)
class _Sentence:
    """One sentence and the line where it starts.

    Attributes:
        line: The line in the body, from 1.
        text: The text of the sentence.
    """

    line: int
    text: str


@dataclass(frozen=True, slots=True)
class State:
    """The state of the reader of the body.

    Attributes:
        texts: The finished texts.
        current: The lines of the open text.
        fence: The open code fence, or an empty string.
    """

    texts: tuple[tuple[_Piece, ...], ...] = ()
    current: tuple[_Piece, ...] = ()
    fence: str = ""


@cache
def _words(name: str) -> tuple[str, ...]:
    """Return the words of one list of `src/spezi/data/ste/`.

    Args:
        name: The file name.

    Returns:
        The words of the file, in their order.
    """
    return tuple(resources.files("spezi").joinpath("data", "ste", name).read_text("utf-8").split())


@cache
def _groups() -> tuple[tuple[str, ...], ...]:
    """Return the groups of verbs with one meaning, one group for each line of `verbs.txt`."""
    return tuple(
        tuple(line.split())
        for line in resources.files("spezi")
        .joinpath("data", "ste", "verbs.txt")
        .read_text("utf-8")
        .splitlines()
        if line.strip()
    )


@cache
def _passive() -> re.Pattern[str]:
    """Return the pattern of a possible passive voice, as in the reference linter."""
    return re.compile(
        r"\b(?:is|are|was|were|been|being)\s+(?:\w+ed|"
        + "|".join(_words("participles.txt"))
        + r")\b(?!\s+(?:to|for|by)\s+\w+ing)",
        re.IGNORECASE,
    )


_ING = re.compile(r"\b(?:a|an|the)\s+([^\W\d_]+ing)\b", re.IGNORECASE)
"""An article before a word that ends in `-ing`."""


def _ing_words(text: str) -> tuple[str, ...]:
    """Return each article with a following `-ing` form of a text (spec 000108).

    Args:
        text: The text of a sentence.

    Returns:
        The places, for example `the following`, without the words of `not-ing.txt`.
    """
    return tuple(
        m.group(0) for m in _ING.finditer(text) if m.group(1).lower() not in _words("not-ing.txt")
    )


def _mask(text: str) -> str:
    """Return a line with inline code, link targets and inline HTML replaced by spaces.

    Args:
        text: The line.

    Returns:
        The line with the same length.
    """
    return reduce(
        lambda acc, pattern: pattern.sub(lambda m: " " * len(m.group(0)), acc),
        (INLINE_CODE, _LINK_TARGET, _HTML),
        text,
    )


def _close(state: State) -> State:
    """Return the state with the open text added to the finished texts.

    Args:
        state: The state.

    Returns:
        The new state.
    """
    return State((*state.texts, state.current) if state.current else state.texts, (), state.fence)


def _cells(line: int, text: str) -> tuple[tuple[_Piece, ...], ...]:
    """Return each cell of a table row as a separate text.

    Args:
        line: The line in the body.
        text: The row.

    Returns:
        One text for each cell that is not empty.
    """
    return tuple(
        (_Piece(line, cell),) for cell in _mask(text).strip().strip("|").split("|") if cell.strip()
    )


def _step(state: State, numbered: tuple[int, str]) -> State:
    """Read one line of the body.

    Args:
        state: The state before the line.
        numbered: The line number and the line.

    Returns:
        The state after the line.
    """
    line, text = numbered
    fence = FENCE.match(text)
    match state.fence, fence, text:
        case "", None, _ if not text.strip() or HEADING.match(text):
            return _close(state)
        case "", None, _ if _TABLE_RULE.match(text) and "-" in text:
            return _close(state)
        case "", None, _ if text.lstrip().startswith("|"):
            closed = _close(state)
            return State((*closed.texts, *_cells(line, text)), (), "")
        case "", None, _ if _LIST_ITEM.match(text):
            closed = _close(state)
            return State(closed.texts, (_Piece(line, _mask(_LIST_ITEM.sub("", text, 1))),), "")
        case "", None, _:
            return State(state.texts, (*state.current, _Piece(line, _mask(text))), "")
        case "", _, _:
            return State(_close(state).texts, (), fence.group(1)[0] * 3 if fence else "")
        case open_fence, _, _ if text.strip().startswith(open_fence):
            return State(state.texts, (), "")
        case _:
            return state


def texts(body: str) -> tuple[tuple[_Piece, ...], ...]:
    """Return the prose texts of a body: paragraphs, list items and table cells (spec 000093).

    Args:
        body: The Markdown body.

    Returns:
        Each text as its lines.
    """
    return _close(reduce(_step, enumerate(body.splitlines(), 1), State())).texts


def _ends(token: str, following: str) -> bool:
    """Tell if a token ends a sentence.

    Args:
        token: The token.
        following: The next token.

    Returns:
        True when the token ends in `.`, `!` or `?` and is no abbreviation of the list.
    """
    end = _SENTENCE_END.search(token)
    core = token[: end.start() + 1].lstrip(_OPENERS) if end else ""
    return bool(
        end
        and core.lower() not in _words("abbreviations.txt")
        and not (_DOTTED.fullmatch(core) and not following.lstrip(_OPENERS)[:1].isupper())
    )


def _sentences(text: tuple[_Piece, ...]) -> tuple[_Sentence, ...]:
    """Return the sentences of one text, each with the line where it starts.

    Args:
        text: The lines of the text.

    Returns:
        The sentences.
    """
    tokens = tuple((piece.line, m.group(0)) for piece in text for m in _TOKEN.finditer(piece.text))
    starts = (
        0,
        *(
            i + 1
            for i, ((_, token), (_, following)) in enumerate(zip(tokens, tokens[1:], strict=False))
            if _ends(token, following)
        ),
    )
    return tuple(
        _Sentence(tokens[start][0], " ".join(token for _, token in tokens[start:end]))
        for start, end in zip(starts, (*starts[1:], len(tokens)), strict=True)
        if start < len(tokens)
    )


def _count(text: str) -> int:
    """Return the count of words of a text: tokens with a letter or a digit.

    Args:
        text: The text.

    Returns:
        The count.
    """
    return sum(1 for token in text.split() if _WORD_CHAR.search(token))


def _sentence_findings(sentence: _Sentence) -> Iterable[_Finding]:
    """Return the findings of one sentence.

    Args:
        sentence: The sentence.

    Returns:
        The warnings for its length, for passive voice, for instructions and for `-ing` forms.
    """
    count = _count(sentence.text)
    signals = len(_SIGNAL.findall(sentence.text))
    return (
        *(
            (_Finding(sentence.line, f"a sentence has {count} words, more than 25 (000093)"),)
            if count > _MAX_WORDS
            else ()
        ),
        *(
            _Finding(sentence.line, f"possible passive voice: '{m.group(0)}' (000093)")
            for m in _passive().finditer(sentence.text)
        ),
        *(
            (_Finding(sentence.line, f"a sentence has {signals} instructions (000093)"),)
            if signals > 1
            else ()
        ),
        *(
            _Finding(sentence.line, f"possible -ing form as a noun or an adjective: '{w}' (000093)")
            for w in _ing_words(sentence.text)
        ),
    )


def _first(all_sentences: tuple[_Sentence, ...], verb: str) -> tuple[int, int, str] | None:
    """Return the first place of a verb of a group of synonyms.

    Args:
        all_sentences: The sentences of the spec, in their order.
        verb: The base form of the verb.

    Returns:
        The index of the sentence, the line and the verb as written, or None.
    """
    pattern = re.compile(rf"\b{verb}(?:s|es|ed|d|ing)?\b", re.IGNORECASE)
    return next(
        (
            (i, s.line, m.group(0))
            for i, s in enumerate(all_sentences)
            for m in (pattern.search(s.text),)
            if m
        ),
        None,
    )


def _synonym_findings(all_sentences: tuple[_Sentence, ...]) -> Iterable[_Finding]:
    """Return a warning for each verb of a group after the first verb of the group in the spec.

    Args:
        all_sentences: The sentences of the spec, in their order.

    Returns:
        The warnings.
    """
    return (
        _Finding(
            line,
            f"one word for one thing: '{written}' and '{places[0][2]}' have one meaning (000093)",
        )
        for group in _groups()
        for places in (sorted(p for p in (_first(all_sentences, v) for v in group) if p),)
        for _, line, written in places[1:]
    )


def findings(body: str) -> tuple[_Finding, ...]:
    """Return the warnings of the rules of ASD-STE100 for one body (spec 000093).

    Args:
        body: The Markdown body of a spec.

    Returns:
        The findings in the order of the lines.
    """
    all_sentences = tuple(s for text in texts(body) for s in _sentences(text))
    found = (
        *(f for s in all_sentences for f in _sentence_findings(s)),
        *_synonym_findings(all_sentences),
    )
    return tuple(sorted(found, key=lambda f: f.line))
