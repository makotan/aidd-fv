"""Tests for FileViewPane (TASK-008).

Verifies load/reload/dirty/save behaviors and message flow via the TuiApp
host (Pilot-driven). FakeFileIO is injected via TuiApp(fio=...) kwarg.
"""

from __future__ import annotations

from pathlib import Path

from textual.widgets import TabbedContent, TabPane, TextArea

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import (
    BinaryFileError,
    FileContent,
    FileTooLargeError,
)


class FakeFileIO:
    """🔵 FileIOService Protocol を満たすテスト用ダブル。"""

    def __init__(
        self,
        *,
        content_map: dict[Path, FileContent] | None = None,
        read_error: Exception | None = None,
        write_error: Exception | None = None,
    ) -> None:
        self._content_map = content_map or {}
        self._read_error = read_error
        self._write_error = write_error
        self.write_calls: list[tuple[Path, str, str]] = []
        self.launch_calls: list[Path] = []

    def read_text(self, path: Path) -> FileContent:
        if self._read_error is not None:
            raise self._read_error
        if path in self._content_map:
            return self._content_map[path]
        return FileContent(
            path=path,
            content="",
            newline="\n",
            size=0,
            language_hint=None,
        )

    def write_text(self, path: Path, content: str, newline: str) -> None:
        if self._write_error is not None:
            raise self._write_error
        self.write_calls.append((path, content, newline))

    def launch_editor(self, path: Path) -> int:
        self.launch_calls.append(path)
        return 0


def _make_content(path: Path, text: str, newline: str = "\n") -> FileContent:
    return FileContent(
        path=path,
        content=text,
        newline=newline,
        size=len(text.encode("utf-8")),
        language_hint=None,
    )


async def test_load_file_populates_text_area(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        assert ta.text == "hello"
        assert pane.dirty is False


async def test_text_edit_marks_dirty_and_updates_label(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "hello world"
        await pilot.pause()
        assert pane.dirty is True
        tabs = pane.query_one("#tabs", TabbedContent)
        view_tab = tabs.get_tab("view-tab")
        assert "*" in str(view_tab.label)


async def test_ctrl_s_saves_and_clears_dirty(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "hello world"
        await pilot.pause()
        assert pane.dirty is True
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert len(fio.write_calls) == 1
        called_path, called_content, called_newline = fio.write_calls[0]
        assert called_path == target
        assert called_content == "hello world"
        assert called_newline == "\n"
        assert pane.dirty is False
        tabs = pane.query_one("#tabs", TabbedContent)
        view_tab = tabs.get_tab("view-tab")
        assert "*" not in str(view_tab.label)


async def test_save_emits_saved_message(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    saved_received: list[bool] = []

    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)

        # Monkeypatch post_message to observe Saved emissions
        orig_post = pane.post_message

        def spy(message: object) -> bool:
            if isinstance(message, FileViewPane.Saved):
                saved_received.append(True)
            return orig_post(message)

        pane.post_message = spy  # type: ignore[method-assign]

        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "edited"
        await pilot.pause()
        pane.save()
        await pilot.pause()
        assert saved_received == [True]


async def test_crlf_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "crlf.txt"
    target.write_text("a\nb\n")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "a\nb\n", newline="\r\n")}
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "a\nb\nc\n"
        await pilot.pause()
        pane.save()
        await pilot.pause()
        assert len(fio.write_calls) == 1
        _, content, newline = fio.write_calls[0]
        assert content == "a\nb\nc\n"
        assert newline == "\r\n"


async def test_file_too_large_shows_warning(tmp_path: Path) -> None:
    target = tmp_path / "big.bin"
    target.write_text("x")
    fio = FakeFileIO(read_error=FileTooLargeError(target, 9999999))
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        assert "too large" in ta.text.lower()
        assert pane.dirty is False


async def test_binary_file_shows_warning(tmp_path: Path) -> None:
    target = tmp_path / "bin.dat"
    target.write_text("x")
    fio = FakeFileIO(read_error=BinaryFileError(target))
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        assert "binary" in ta.text.lower()
        assert pane.dirty is False


async def test_write_error_keeps_dirty_and_no_saved(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "hello")},
        write_error=OSError("disk full"),
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    saved_received: list[bool] = []

    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        orig_post = pane.post_message

        def spy(message: object) -> bool:
            if isinstance(message, FileViewPane.Saved):
                saved_received.append(True)
            return orig_post(message)

        pane.post_message = spy  # type: ignore[method-assign]

        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "edited"
        await pilot.pause()
        assert pane.dirty is True
        pane.save()
        await pilot.pause()
        assert pane.dirty is True
        assert saved_received == []


async def test_save_noop_when_no_path(tmp_path: Path) -> None:
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.save()  # no current path; should not raise
        await pilot.pause()
        assert fio.write_calls == []


async def test_reload_noop_when_no_path(tmp_path: Path) -> None:
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.reload()
        await pilot.pause()
        # No content was loaded; TextArea text remains empty (or whatever)
        ta = pane.query_one("#text-area", TextArea)
        assert ta.text == ""


async def test_ctrl_r_invokes_reload(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        # Edit, then ctrl+r should reload from fio (resetting to "hello")
        ta.text = "garbage"
        await pilot.pause()
        assert pane.dirty is True
        # Update fake to verify reload reads again
        fio._content_map[target] = _make_content(target, "hello")
        await pilot.press("ctrl+r")
        await pilot.pause()
        assert ta.text == "hello"
        assert pane.dirty is False


async def test_view_pane_replaces_placeholder_in_layout(tmp_path: Path) -> None:
    """The center pane id `view` should host a FileViewPane (not Static)."""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one("#view", FileViewPane)
        assert pane is not None
        # Tabs exist with View and Diff
        tabs = pane.query_one("#tabs", TabbedContent)
        view_tab = tabs.query_one("#view-tab", TabPane)
        diff_tab = tabs.query_one("#diff-tab", TabPane)
        assert view_tab is not None
        assert diff_tab is not None


# --- TASK-009: AnnotatedTextArea integration tests are split out into ----------
# tests/test_file_view_pane_changed_lines.py to keep this file under 500 lines.
