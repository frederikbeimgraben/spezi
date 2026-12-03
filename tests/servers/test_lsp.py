"""Tests of `specs lsp`, the language server (spec 000088)."""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import AsyncGenerator, Callable, Coroutine, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Protocol, cast

import pytest
from conftest import Kit, git, write_rule
from lsprotocol import types
from pygls.exceptions import JsonRpcException
from pygls.lsp.client import LanguageClient

from spezi.servers import lsp

type Seen = dict[str, list[types.Diagnostic]]


class _Client(Protocol):
    """The typed parts of the client of pygls that the tests use."""

    def feature(
        self, name: str
    ) -> Callable[[Callable[[types.PublishDiagnosticsParams], None]], object]:
        """Return the decorator that registers a handler for a notification.

        Args:
            name: The name of the notification.
        """
        ...

    async def start_io(self, cmd: str, *args: str, cwd: Path, env: dict[str, str]) -> None:
        """Start the server as a process and talk to it on stdin and stdout.

        Args:
            cmd: The program.
            *args: Its arguments.
            cwd: The folder to run in.
            env: The environment.
        """
        ...


@asynccontextmanager
async def _session(
    kit: Kit, project: Path, *, links: bool = False, root: Path | None = None
) -> AsyncGenerator[tuple[LanguageClient, Seen]]:
    """Start the server in the project and initialize it.

    Args:
        kit: The kit.
        project: The folder to start the server in.
        links: Whether the client takes a `LocationLink` as the definition.
        root: The root of the workspace, else `project`.

    Yields:
        The client and the last diagnostics of each URI.
    """
    client = LanguageClient("test", "1")
    typed = cast("_Client", client)
    seen: Seen = {}

    def published(params: types.PublishDiagnosticsParams) -> None:
        """Keep the last diagnostics of a URI.

        Args:
            params: The diagnostics.
        """
        seen[params.uri] = list(params.diagnostics)

    typed.feature(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)(published)
    await typed.start_io(sys.executable, "-m", "spezi", "lsp", cwd=project, env=dict(kit.env))
    await client.initialize_async(
        types.InitializeParams(
            capabilities=types.ClientCapabilities(
                text_document=types.TextDocumentClientCapabilities(
                    definition=types.DefinitionClientCapabilities(link_support=links)
                )
            ),
            root_uri=(root or project).resolve().as_uri(),
        )
    )
    client.initialized(types.InitializedParams())
    try:
        yield client, seen
    finally:
        await client.shutdown_async(None)
        client.exit(None)
        await client.stop()


async def _until[T](found: Callable[[], T | None]) -> T:
    """Wait until a value is there.

    Args:
        found: Returns the value, or None while it is missing.

    Returns:
        The value.
    """
    for _ in range(400):
        value = found()
        if value is not None:
            return value
        await asyncio.sleep(0.05)
    raise AssertionError("no value after 20 s")


KIT = "github.com/frederikbeimgraben/spezi"


def _run(test: Coroutine[None, None, None]) -> None:
    """Run one async test.

    Args:
        test: The test.
    """
    asyncio.run(test)


def _rule(project: Path, number: str, name: str, text: str) -> Path:
    """Write one style rule to the project.

    Args:
        project: The root of the project.
        number: The number.
        name: The name of the file.
        text: The rule text.

    Returns:
        The file.
    """
    (project / "src").mkdir(exist_ok=True)
    return write_rule(project, "style/code/names", number, name, f"Rule {name}", "style", text)


def _open(client: LanguageClient, path: Path) -> str:
    """Open a file in the server.

    Args:
        client: The client.
        path: The file.

    Returns:
        The URI of the file.
    """
    uri = path.resolve().as_uri()
    client.text_document_did_open(
        types.DidOpenTextDocumentParams(
            text_document=types.TextDocumentItem(
                uri=uri, language_id="markdown", version=1, text=path.read_text(encoding="utf-8")
            )
        )
    )
    return uri


def test_the_server_shows_the_errors_of_the_project(kit: Kit, project: Path) -> None:
    """At the start the server shows each error at its line, and a save removes a fixed one."""
    path = _rule(project, "000100", "short-names", "A name must be short.")
    assert kit.run(project, "install", "--raw").code == 0
    path.write_text(
        path.read_text(encoding="utf-8").replace("updated: 2026-11-27", "updated: today"),
        encoding="utf-8",
    )
    uri = path.resolve().as_uri()

    async def test() -> None:
        async with _session(kit, project) as (client, seen):
            first = await _until(lambda: seen.get(uri) or None)
            assert [(d.range.start.line, d.severity) for d in first] == [
                (6, types.DiagnosticSeverity.Error)
            ]
            assert "updated must be YYYY-MM-DD" in first[0].message
            path.write_text(
                path.read_text(encoding="utf-8").replace("updated: today", "updated: 2026-11-27"),
                encoding="utf-8",
            )
            client.text_document_did_save(
                types.DidSaveTextDocumentParams(text_document=types.TextDocumentIdentifier(uri=uri))
            )
            await _until(lambda: True if seen.get(uri) == [] else None)

    _run(test())


def test_the_server_checks_the_text_while_it_changes(kit: Kit, project: Path) -> None:
    """A change of an open file shows the errors of the text in the editor."""
    path = _rule(project, "000100", "short-names", "A name must be short.")
    assert kit.run(project, "install", "--raw").code == 0
    changed = path.read_text(encoding="utf-8").replace("short.", "short, see §000999.")

    async def test() -> None:
        async with _session(kit, project) as (client, seen):
            uri = _open(client, path)
            client.text_document_did_change(
                types.DidChangeTextDocumentParams(
                    text_document=types.VersionedTextDocumentIdentifier(uri=uri, version=2),
                    content_changes=[types.TextDocumentContentChangeWholeDocument(text=changed)],
                )
            )
            found = await _until(lambda: seen.get(uri) or None)
            assert [(d.range.start.line, d.message) for d in found] == [
                (14, f"use (spec 000999) in place of §000999 ({KIT}:000017)")
            ]

    _run(test())


def _referring(kit: Kit, project: Path) -> tuple[Path, Path]:
    """Write a rule and a second rule that refers to it, then install.

    Args:
        kit: The kit.
        project: The root of the project.

    Returns:
        The rule and the rule that refers to it.
    """
    rule = _rule(project, "000100", "short-names", "A name must be short.")
    other = _rule(project, "000101", "long-names", "A name must not be long (spec 000100).")
    assert kit.run(project, "install", "--raw").code == 0
    return rule, other


def test_the_hover_shows_the_rule(kit: Kit, project: Path) -> None:
    """The hover over a reference shows the short form, the title, the status and the text."""
    _, other = _referring(kit, project)

    async def test() -> None:
        async with _session(kit, project) as (client, _):
            uri = _open(client, other)
            hover = await client.text_document_hover_async(
                types.HoverParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(line=14, character=31),
                )
            )
            assert hover is not None
            assert isinstance(hover.contents, types.MarkupContent)
            text = hover.contents.value
            assert "`000100` (" in text
            assert "S/code/names" not in text
            assert "Rule short-names" in text
            assert "approved" in text
            assert "A name must be short." in text
            assert hover.range == types.Range(
                start=types.Position(line=14, character=30),
                end=types.Position(line=14, character=36),
            )

    _run(test())


def test_the_definition_opens_the_spec(kit: Kit, project: Path) -> None:
    """The definition of a reference is the first line of the file of the rule."""
    rule, other = _referring(kit, project)

    async def test() -> None:
        async with _session(kit, project) as (client, _):
            uri = _open(client, other)
            found = await client.text_document_definition_async(
                types.DefinitionParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(line=14, character=31),
                )
            )
            assert isinstance(found, types.Location)
            assert found.uri == rule.resolve().as_uri()
            assert found.range.start.line == 0

    _run(test())


def test_the_server_writes_no_file(kit: Kit, project: Path) -> None:
    """The server shows a stale index as an error and does not write it."""
    _rule(project, "000100", "short-names", "A name must be short.")
    index = project / "specs" / "README.md"
    before = index.read_text(encoding="utf-8")
    uri = index.resolve().as_uri()

    async def test() -> None:
        async with _session(kit, project) as (_, seen):
            found = await _until(lambda: seen.get(uri) or None)
            assert "the index is not current" in found[0].message

    _run(test())
    assert index.read_text(encoding="utf-8") == before


def test_the_link_marks_the_reference_in_the_code(kit: Kit, project: Path) -> None:
    """With links, the definition marks only the rule ID in the code, not the whole line."""
    rule = _rule(project, "000100", "short-names", "A name must be short.")
    code = project / "src" / "names.py"
    code.write_text("# Short names, see (spec 000100).\n", encoding="utf-8")
    assert kit.run(project, "configure", "code_dirs", "src").code == 0
    assert kit.run(project, "install", "--raw").code == 0

    async def test() -> None:
        async with _session(kit, project, links=True) as (client, _):
            uri = _open(client, code)
            found = await client.text_document_definition_async(
                types.DefinitionParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(line=0, character=27),
                )
            )
            assert isinstance(found, list)
            assert [
                (f.target_uri, f.origin_selection_range)
                for f in found
                if isinstance(f, types.LocationLink)
            ] == [
                (
                    rule.resolve().as_uri(),
                    types.Range(
                        start=types.Position(line=0, character=25),
                        end=types.Position(line=0, character=31),
                    ),
                )
            ]

    _run(test())


def test_a_request_before_initialize_gets_the_error_32002(kit: Kit, project: Path) -> None:
    """A request before `initialize` gets the error ServerNotInitialized (spec 000392)."""

    async def test() -> None:
        client = LanguageClient("test", "1")
        typed = cast("_Client", client)
        await typed.start_io(sys.executable, "-m", "spezi", "lsp", cwd=project, env=dict(kit.env))
        try:
            with pytest.raises(JsonRpcException) as stop:
                await client.text_document_hover_async(
                    types.HoverParams(
                        text_document=types.TextDocumentIdentifier(uri=project.as_uri()),
                        position=types.Position(line=0, character=0),
                    )
                )
            assert stop.value.code == -32002
        finally:
            client.exit(None)
            await client.stop()

    _run(test())


def test_an_untitled_document_gets_no_diagnostics(kit: Kit, project: Path) -> None:
    """The server checks no document without a file, and gives it no hover (spec 000393)."""
    assert kit.run(project, "install", "--raw").code == 0
    uri = "untitled:Untitled-1"
    text = "A name must be short, see §000999 (spec 000999).\n"

    async def test() -> None:
        async with _session(kit, project) as (client, seen):
            client.text_document_did_open(
                types.DidOpenTextDocumentParams(
                    text_document=types.TextDocumentItem(
                        uri=uri, language_id="markdown", version=1, text=text
                    )
                )
            )
            client.text_document_did_change(
                types.DidChangeTextDocumentParams(
                    text_document=types.VersionedTextDocumentIdentifier(uri=uri, version=2),
                    content_changes=[types.TextDocumentContentChangeWholeDocument(text=text)],
                )
            )
            hover = await client.text_document_hover_async(
                types.HoverParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(line=0, character=40),
                )
            )
            await asyncio.sleep(1)
            assert hover is None
            assert not [u for u in seen if "untitled" in u.lower()], seen

    _run(test())


def test_the_server_finds_the_project_above_the_workspace(kit: Kit, project: Path) -> None:
    """A workspace in a subfolder uses the nearest folder above with `spezi.toml` (spec 000088)."""
    path = _rule(project, "000100", "short-names", "A name must be short.")
    assert kit.run(project, "install", "--raw").code == 0
    path.write_text(
        path.read_text(encoding="utf-8").replace("updated: 2026-11-27", "updated: today"),
        encoding="utf-8",
    )
    uri = path.resolve().as_uri()

    async def test() -> None:
        async with _session(kit, project, root=project / "src") as (_, seen):
            first = await _until(lambda: seen.get(uri) or None)
            assert "updated must be YYYY-MM-DD" in first[0].message

    _run(test())


def test_the_server_without_a_project_is_silent(kit: Kit, tmp_path: Path) -> None:
    """Without `spezi.toml` the server sends no diagnostics and no hover (spec 000088)."""
    folder = tmp_path / "plain"
    folder.mkdir()
    path = folder / "notes.md"
    path.write_text("A name must be short (spec 000100).\n", encoding="utf-8")

    async def test() -> None:
        async with _session(kit, folder) as (client, seen):
            uri = _open(client, path)
            hover = await client.text_document_hover_async(
                types.HoverParams(
                    text_document=types.TextDocumentIdentifier(uri=uri),
                    position=types.Position(line=0, character=30),
                )
            )
            await asyncio.sleep(1)
            assert hover is None
            assert not [d for ds in seen.values() for d in ds], seen

    _run(test())


def test_the_server_gives_the_version_of_the_package() -> None:
    """The server gives the version of the package (spec 000207)."""
    from spezi.servers import lsp
    from spezi.version import package_version

    assert lsp.server.version == package_version()


def _hover_on(kit: Kit, project: Path, path: Path, word: str) -> types.Hover | None:
    """Return the hover on the first place of a text in a file.

    Args:
        kit: The kit.
        project: The root of the project.
        path: The file.
        word: The text to hover on.

    Returns:
        The hover, or None.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    line = next(i for i, text in enumerate(lines) if word in text)
    position = types.Position(line=line, character=lines[line].index(word) + 2)

    async def test() -> types.Hover | None:
        async with _session(kit, project) as (client, _):
            return await client.text_document_hover_async(
                types.HoverParams(
                    text_document=types.TextDocumentIdentifier(uri=_open(client, path)),
                    position=position,
                )
            )

    return asyncio.run(test())


def test_the_hover_at_a_ref_shows_the_rule_at_the_ref(kit: Kit, project: Path) -> None:
    """The hover over `(spec @<ref>:NNN)` shows the text at the ref, as `spezi show` (000088)."""
    rule = _rule(project, "000100", "short-names", "A name must be short.")
    assert kit.run(project, "install", "--raw").code == 0
    git(project, "add", "-A")
    git(project, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "v1")
    git(project, "tag", "v1")
    rule.write_text(
        rule.read_text(encoding="utf-8").replace("must be short", "must be very short"),
        encoding="utf-8",
    )
    other = _rule(
        project,
        "000101",
        "long-names",
        "A name must not be long"
        " (spec @v1:000100, github.com/frederikbeimgraben/spezi@other:000001).",
    )
    assert kit.run(project, "install", "--raw").code == 0
    hover = _hover_on(kit, project, other, "@v1:000100")
    assert hover is not None
    assert isinstance(hover.contents, types.MarkupContent)
    assert "`@v1:000100` (approved)" in hover.contents.value
    assert "A name must be short." in hover.contents.value
    assert _hover_on(kit, project, other, "spezi@other:000001") is None


def test_a_hover_on_a_file_that_cannot_be_read_gets_no_rule(kit: Kit, project: Path) -> None:
    """A hover on a missing file or a file that is no UTF-8 gets None, not an error."""
    path = _rule(project, "000100", "short-names", "A name must be short.")
    assert kit.run(project, "install", "--raw").code == 0
    broken = path.with_name("000101_broken.md")
    broken.write_bytes(b"\xff\xfe(spec 000100)\n")

    async def test() -> None:
        async with _session(kit, project) as (client, _):
            for file in (path.with_name("000102_missing.md"), broken):
                hover = await client.text_document_hover_async(
                    types.HoverParams(
                        text_document=types.TextDocumentIdentifier(uri=file.resolve().as_uri()),
                        position=types.Position(line=0, character=3),
                    )
                )
                assert hover is None

    _run(test())


def test_a_check_of_the_project_does_not_hold_other_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A check runs in a thread, and other requests get their answer first (spec 000324)."""

    def slow(root: Path | None, texts: Mapping[Path, str]) -> dict[Path, tuple[object, ...]]:
        """Check slowly.

        Args:
            root: The root of the project.
            texts: The changed texts.

        Returns:
            No diagnostics.
        """
        del root, texts
        time.sleep(0.5)
        return {}

    monkeypatch.setattr(lsp, "_found", slow)
    order: list[str] = []

    async def answer() -> None:
        """Answer a request while the check runs."""
        await asyncio.sleep(0.05)
        order.append("answer")

    async def check() -> None:
        """Run the check."""
        await lsp.checked(None, {})
        order.append("check")

    async def test() -> None:
        """Run the check and the answer together."""
        await asyncio.gather(check(), answer())

    _run(test())
    assert order == ["answer", "check"]
