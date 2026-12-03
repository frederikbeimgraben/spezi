"""`spezi lsp`: the language server of the specs on stdin and stdout (spec 000088).

The server shows the errors of `spezi check` at their line. It checks the whole project when
the client starts it and after each save, and the open file 300 ms after its last change, with
the text in the editor. On a reference to a rule it gives a hover with the rule and a
definition. It writes no file.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from lsprotocol import types
from pygls.exceptions import JsonRpcServerNotInitialized
from pygls.lsp.server import LanguageServer
from pygls.uris import to_fs_path

from spezi.checks.check import nested, run
from spezi.commands.queries import located
from spezi.errors import SpeziError
from spezi.specs.project import (
    CONFIG_NAME,
    NUMBER,
    PREFIXES,
    REPO,
    ConfigError,
    Project,
    Spec,
    editing,
    find_root,
    parse_front_matter,
    without_ref,
)
from spezi.specs.refs import LOOSE_ITEM, items, markdown_files
from spezi.version import package_version

_DELAY = 0.3
_LOCATED = re.compile(r"^(?P<file>[^\s:][^:]*?)(?::(?P<line>[0-9]+))?: (?P<text>.+)$")
_RULE_ID = rf"(?:{REPO}:)?(?:(?:{PREFIXES})/[a-z0-9-]+/[a-z0-9-]+/)?{NUMBER}"
_IN_FRONT_MATTER = re.compile(rf"(?<![\w/.:-])({_RULE_ID})(?![0-9])")

_WARNING = "warning: "

type _Found = Mapping[Path, tuple[types.Diagnostic, ...]]


@dataclass(slots=True)
class State:
    """What the server keeps between two requests.

    Attributes:
        published: The files that have diagnostics in the client.
        pending: The waiting check of each changed file by URI.
        running: The lock that lets one check run at a time.
    """

    published: frozenset[Path] = frozenset()
    pending: dict[str, asyncio.Task[None]] = field(default_factory=dict[str, "asyncio.Task[None]"])
    running: asyncio.Lock = field(default_factory=asyncio.Lock)


server = LanguageServer("spezi", package_version())
state = State()


def _diagnostic(line: int, text: str) -> types.Diagnostic:
    """Return the diagnostic of one error or of one warning (spec 000093).

    Args:
        line: The line of the error, from 1.
        text: The text of the error, or `warning: ` and the text of a warning.

    Returns:
        The diagnostic over the whole line.
    """
    place = types.Range(
        start=types.Position(line=line - 1, character=0), end=types.Position(line=line, character=0)
    )
    warning = text.startswith(_WARNING)
    severity = types.DiagnosticSeverity.Warning if warning else types.DiagnosticSeverity.Error
    message = text.removeprefix(_WARNING)
    return types.Diagnostic(range=place, message=message, severity=severity, source="spezi")


def _place(root: Path, error: str) -> tuple[Path, types.Diagnostic]:
    """Return the file and the diagnostic of one error.

    Args:
        root: The root of the project.
        error: The error line of the check.

    Returns:
        The file of the error, or `spezi.toml` for a folder, a missing file or an error without
        a file, and the diagnostic.
    """
    found = _LOCATED.match(error)
    return (
        ((root / found["file"]).resolve(), _diagnostic(int(found["line"] or 1), found["text"]))
        if found and (root / found["file"]).is_file()
        else ((root / CONFIG_NAME).resolve(), _diagnostic(1, error))
    )


def diagnostics(root: Path, errors: Iterable[str]) -> _Found:
    """Return the diagnostics of the errors by file.

    Args:
        root: The root of the project.
        errors: The error lines of the check.

    Returns:
        The diagnostics of each file with an error.
    """
    placed = tuple(_place(root, e) for e in errors)
    return {
        path: tuple(d for p, d in placed if p == path)
        for path in dict.fromkeys(p for p, _ in placed)
    }


def check(root: Path, texts: Mapping[Path, str]) -> tuple[str, ...]:
    """Run the check of the project without a write.

    Args:
        root: The root of the project.
        texts: The text of each file that the editor changed, by absolute path.

    Returns:
        The error lines and the warning lines, or the error of `spezi.toml` when it is not valid.
    """
    try:
        with editing(texts):
            _, errors, warnings = run(Project.open(root), write=False)
            return (*errors, *warnings)
    except ConfigError as error:
        return (str(error),)


def _root(ls: LanguageServer) -> Path | None:
    """Return the root of the project from the root of the workspace upward (spec 000088).

    Args:
        ls: The server.

    Returns:
        The nearest folder with `spezi.toml` from the root of the workspace upward, or from the
        current folder when the client gave no root, or None when no folder has one.
    """
    return find_root(Path(ls.workspace.root_path or Path.cwd()))


def _ready(ls: LanguageServer) -> bool:
    """Return whether the client initialized the server.

    Args:
        ls: The server.

    Returns:
        True after the request `initialize`.
    """
    try:
        _ = ls.workspace
    except RuntimeError:
        return False
    return True


def _needs_ready(ls: LanguageServer) -> None:
    """Stop a request that comes before `initialize` with the error -32002 (spec 000392).

    Args:
        ls: The server.

    Raises:
        JsonRpcServerNotInitialized: The client did not initialize the server.
    """
    match _ready(ls):
        case True:
            pass
        case False:
            raise JsonRpcServerNotInitialized


def _on_disk(uri: str) -> bool:
    """Return whether a document is a file, not for example an `untitled:` document (spec 000393).

    Args:
        uri: The URI of the document.

    Returns:
        True for a URI with the scheme `file`.
    """
    return uri.startswith("file:")


def _path(uri: str) -> Path:
    """Return the file of a URI.

    Args:
        uri: The URI.

    Returns:
        The absolute path.
    """
    return Path(to_fs_path(uri) or uri).resolve()


def _publish(ls: LanguageServer, found: _Found, paths: Iterable[Path]) -> None:
    """Send the diagnostics of some files to the client, an empty list for a file without one.

    Args:
        ls: The server.
        found: The diagnostics by file.
        paths: The files.
    """
    for path in paths:
        ls.text_document_publish_diagnostics(
            types.PublishDiagnosticsParams(uri=path.as_uri(), diagnostics=list(found.get(path, ())))
        )


def _found(root: Path | None, texts: Mapping[Path, str]) -> _Found:
    """Return the diagnostics of a check of the project.

    Args:
        root: The root of the project, or None without a project.
        texts: The text of each file that the editor changed, by absolute path.

    Returns:
        The diagnostics of each file, or none without a project.
    """
    return diagnostics(root, check(root, texts)) if root else {}


async def checked(root: Path | None, texts: Mapping[Path, str]) -> _Found:
    """Run the check in a thread, one at a time, so that other requests get an answer (000324).

    Args:
        root: The root of the project, or None without a project.
        texts: The text of each file that the editor changed, by absolute path.

    Returns:
        The diagnostics of each file.
    """
    async with state.running:
        return await asyncio.to_thread(_found, root, texts)


async def _check_project(ls: LanguageServer) -> None:
    """Check the whole project from the disk and replace every diagnostic.

    Args:
        ls: The server.
    """
    found = await checked(_root(ls), {})
    _publish(ls, found, (*state.published, *(p for p in found if p not in state.published)))
    state.published = frozenset(found)


async def _check_file(ls: LanguageServer, uri: str) -> None:
    """Check one open file with the text in the editor and replace its diagnostics.

    Args:
        ls: The server.
        uri: The URI of the file.
    """
    path = _path(uri)
    found = await checked(_root(ls), {path: ls.workspace.get_text_document(uri).source})
    _publish(ls, found, (path,))
    state.published = state.published | {path} if path in found else state.published - {path}


async def _later(ls: LanguageServer, uri: str) -> None:
    """Check one file after the delay.

    Args:
        ls: The server.
        uri: The URI of the file.
    """
    await asyncio.sleep(_DELAY)
    await _check_file(ls, uri)


def _cancel(uri: str) -> None:
    """Stop the waiting check of one file.

    Args:
        uri: The URI of the file.
    """
    match state.pending.pop(uri, None):
        case asyncio.Task() as task:
            task.cancel()
        case _:
            pass


def _kind(project: Project, path: Path) -> str | None:
    """Return the kind of a file that the server serves.

    Args:
        project: The project.
        path: The absolute path of the file.

    Returns:
        `spec` for a Markdown file below `specs/`, `text` for a different Markdown file that git
        tracks or a file of `code_dirs` with a suffix of the code, else None.
    """
    rel = path.relative_to(project.root).as_posix() if path.is_relative_to(project.root) else ""
    spec = path.is_relative_to(project.specs_dir) and path.suffix == ".md"
    inside = any(path.is_relative_to(project.root / d) for d in project.config.code_dirs)
    code = path.suffix in project.config.code_suffixes and inside and not nested(project.root, path)
    match spec, code or rel in markdown_files(project.root):
        case True, _:
            return "spec"
        case _, True:
            return "text"
        case _:
            return None


def _front_matter_end(lines: list[str]) -> int:
    """Return the line after the front matter.

    Args:
        lines: The lines of the file.

    Returns:
        The line of the second `---`, from 0, or 0 without front matter.
    """
    return (
        next(
            (n for n, line in enumerate(lines[1:], 1) if line == "---"),
            0,
        )
        if lines[:1] == ["---"]
        else 0
    )


def _span(line: int, start: int, end: int) -> types.Range:
    """Return the range of a part of one line.

    Args:
        line: The line, from 0.
        start: The first column, from 0.
        end: The column after the part.

    Returns:
        The range.
    """
    return types.Range(
        start=types.Position(line=line, character=start),
        end=types.Position(line=line, character=end),
    )


def reference(kind: str, text: str, line: int, column: int) -> tuple[str, types.Range] | None:
    """Return the rule ID at a position and the range of the rule ID.

    Args:
        kind: `spec` or `text`, see `_kind`.
        text: The text of the file.
        line: The line, from 0.
        column: The column, from 0.

    Returns:
        The ID and its range: a rule ID in the front matter of a spec, else a rule ID in a
        `(spec ...)` reference. None when there is no reference at the position.
    """
    lines = text.splitlines()
    here = lines[line] if 0 <= line < len(lines) else ""
    front = kind == "spec" and 0 < line < _front_matter_end(lines)
    found = (
        ((m[1], m.start(1), m.end(1)) for m in _IN_FRONT_MATTER.finditer(here))
        if front
        else ((i.text, i.start, i.end) for i in items(here) if LOOSE_ITEM.fullmatch(i.text))
    )
    return next(
        ((ref, _span(line, start, end)) for ref, start, end in found if start <= column <= end),
        None,
    )


def _in_copy(project: Project, path: Path, ref: str) -> str:
    """Return the ID with the repository of the copy that holds the file.

    Args:
        project: The project.
        path: The absolute path of the file.
        ref: The ID.

    Returns:
        The ID. A short ID in a copy gets the repository of the copy.
    """
    repo = next(
        (r for r in project.copies() if path.is_relative_to(project.upstream_dir / r)), None
    )
    match repo:
        case str() if ref.startswith("@"):
            return f"{repo}{ref}"
        case str() if ":" not in ref:
            return f"{repo}:{ref}"
        case _:
            return ref


def _project(ls: LanguageServer) -> Project | None:
    """Return the project of the workspace.

    Args:
        ls: The server.

    Returns:
        The project, or None when no folder has `spezi.toml` or it is not valid.
    """
    root = _root(ls)
    try:
        return Project.open(root) if root else None
    except ConfigError:
        return None


def _text(ls: LanguageServer, uri: str) -> str | None:
    """Return the text of a document: the text of the editor, else the file.

    Args:
        ls: The server.
        uri: The URI of the document.

    Returns:
        The text, or None when the file is missing or no UTF-8.
    """
    try:
        return ls.workspace.get_text_document(uri).source
    except (OSError, UnicodeDecodeError):
        return None


def target(
    ls: LanguageServer, uri: str, position: types.Position
) -> tuple[Spec, types.Range] | None:
    """Return the rule of the reference at a position and the range of the reference.

    Args:
        ls: The server.
        uri: The URI of the file.
        position: The position.

    Returns:
        The spec and the range, or None when there is no reference or no rule.
    """
    match _rule_id(ls, uri, position):
        case (project, ref, span):
            spec = project.find(ref)
            return (spec, span) if spec else None
        case None:
            return None


def _rule_id(
    ls: LanguageServer, uri: str, position: types.Position
) -> tuple[Project, str, types.Range] | None:
    """Return the project, the full rule ID of the reference at a position and its range.

    Args:
        ls: The server.
        uri: The URI of the file.
        position: The position.

    Returns:
        The project, the ID with the repository of a copy, and the range, or None when there is
        no reference.
    """
    path = _path(uri)
    project = _project(ls)
    kind = _kind(project, path) if project and _on_disk(uri) else None
    text = _text(ls, uri) if kind else None
    found = reference(kind, text, position.line, position.character) if kind and text else None
    match (project, found):
        case (Project(), (ref, span)):
            return project, _in_copy(project, path, ref), span
        case _:
            return None


def _hover_at_ref(project: Project, ref: str) -> str | None:
    """Return the text of the hover of a rule at a ref, as `spezi show` reads it (spec 000088).

    Args:
        project: The project.
        ref: The full rule ID with `@<ref>`.

    Returns:
        The hover text, or None when `spezi show` gives an error for the ID.
    """
    try:
        parsed = parse_front_matter(located(project, ref)[1])
    except SpeziError:
        return None
    match parsed:
        case (meta, _, body):
            title, status = meta.get("title", ""), meta.get("status", "")
            return f"`{ref}` ({status})\n\n**{title}**\n\n---\n\n{body.strip()}\n"
        case None:
            return None


def _hover_text(spec: Spec) -> str:
    """Return the text of the hover of a rule.

    Args:
        spec: The rule.

    Returns:
        The short form, the status, the title and the text after the front matter, as Markdown.
    """
    return f"`{spec.short}` ({spec.status})\n\n**{spec.title}**\n\n---\n\n{spec.body.strip()}\n"


@server.feature(types.INITIALIZED)
async def initialized(ls: LanguageServer, params: types.InitializedParams) -> None:
    """Check the whole project when the client starts the server.

    Args:
        ls: The server.
        params: The parameters.
    """
    await _check_project(ls)


@server.feature(types.TEXT_DOCUMENT_DID_CHANGE)
def changed(ls: LanguageServer, params: types.DidChangeTextDocumentParams) -> None:
    """Check the changed file 300 ms after its last change.

    Args:
        ls: The server.
        params: The parameters.
    """
    uri = params.text_document.uri
    match _ready(ls) and _on_disk(uri):
        case True:
            _cancel(uri)
            state.pending[uri] = asyncio.ensure_future(_later(ls, uri))
        case False:
            pass


@server.feature(types.TEXT_DOCUMENT_DID_SAVE)
async def saved(ls: LanguageServer, params: types.DidSaveTextDocumentParams) -> None:
    """Check the whole project after a save.

    Args:
        ls: The server.
        params: The parameters.
    """
    match _ready(ls):
        case True:
            _cancel(params.text_document.uri)
            await _check_project(ls)
        case False:
            pass


@server.feature(types.TEXT_DOCUMENT_HOVER)
def hover(ls: LanguageServer, params: types.HoverParams) -> types.Hover | None:
    """Show the rule of the reference under the cursor.

    Args:
        ls: The server.
        params: The parameters.

    Returns:
        The hover, or None.
    """
    _needs_ready(ls)
    match _rule_id(ls, params.text_document.uri, params.position):
        case (project, ref, span) if without_ref(ref)[1] is not None:
            value = _hover_at_ref(project, ref)
        case (project, ref, span):
            spec = project.find(ref)
            value = _hover_text(spec) if spec else None
        case None:
            return None
    return (
        None
        if value is None
        else types.Hover(
            contents=types.MarkupContent(kind=types.MarkupKind.Markdown, value=value),
            range=span,
        )
    )


def _links(ls: LanguageServer) -> bool:
    """Return whether the client takes a `LocationLink` as the definition.

    Args:
        ls: The server.

    Returns:
        True when the client gives `linkSupport` for the definition.
    """
    document = ls.client_capabilities.text_document
    definition = document.definition if document else None
    return bool(definition and definition.link_support)


@server.feature(types.TEXT_DOCUMENT_DEFINITION)
def definition(
    ls: LanguageServer, params: types.DefinitionParams
) -> types.Location | list[types.LocationLink] | None:
    """Give the first line of the file of the rule under the cursor.

    Args:
        ls: The server.
        params: The parameters.

    Returns:
        A link with the range of the reference when the client takes links, else the location,
        or None.
    """
    _needs_ready(ls)
    start = types.Position(line=0, character=0)
    top = types.Range(start=start, end=start)
    match target(ls, params.text_document.uri, params.position), _links(ls):
        case (spec, span), True:
            return [
                types.LocationLink(
                    target_uri=spec.path.resolve().as_uri(),
                    target_range=top,
                    target_selection_range=top,
                    origin_selection_range=span,
                )
            ]
        case (spec, _), False:
            return types.Location(uri=spec.path.resolve().as_uri(), range=top)
        case _:
            return None


def serve() -> int:
    """Run the server on stdin and stdout.

    Returns:
        The exit code 0 after the client closed the connection.
    """
    server.start_io()
    return 0
