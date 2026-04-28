"""Tests for FileViewPane (TASK-008).

Verifies load/reload/dirty/save behaviors and message flow via the TuiApp
host (Pilot-driven). FakeFileIO is injected via TuiApp(fio=...) kwarg.
"""

from __future__ import annotations

from pathlib import Path

from textual.containers import Horizontal
from textual.widgets import Static, TabbedContent, TabPane, TextArea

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


# --- TASK 001 (click-to-copy-path) F-1/F-3: header-click copy + flash ---------


class _CopySpy:
    """🔵 app.copy_to_clipboard スパイ (monkeypatch で付与する)。"""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, text: str) -> None:
        self.calls.append(text)


async def test_header_click_copies_relative_path(tmp_path: Path) -> None:
    """ファイル読込後にヘッダクリックで cwd 相対パスがコピーされる。"""
    target = tmp_path / "sub" / "file.txt"
    target.parent.mkdir()
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause()
        assert spy.calls == [str(target.relative_to(tmp_path))]


async def test_header_click_copies_absolute_path_when_outside_cwd(
    tmp_path: Path,
) -> None:
    """cwd 外ファイル時、絶対パス文字列が copy_to_clipboard に渡される。"""
    outside = tmp_path / "outside.txt"
    outside.write_text("hello")
    inner = tmp_path / "inner"
    inner.mkdir()
    fio = FakeFileIO(content_map={outside: _make_content(outside, "hello")})
    # cwd は inner に設定 → outside は inner の外
    app = TuiApp(root_path=inner, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(outside)
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause()
        assert spy.calls == [str(outside)]


async def test_header_click_noop_when_no_path(tmp_path: Path) -> None:
    """未ロード時のヘッダクリックは copy_to_clipboard を呼ばない。"""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        await pilot.click("#file-view-path")
        await pilot.pause()
        assert spy.calls == []


async def test_header_click_noop_after_clear(tmp_path: Path) -> None:
    """clear() 後の状態でヘッダをクリックしても copy_to_clipboard は呼ばれない。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.clear()
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause()
        assert spy.calls == []


async def test_header_click_copies_raw_path_even_when_truncated(
    tmp_path: Path,
) -> None:
    """truncate_path_left で省略表示されていても、コピーは省略前パス。"""
    deep_dir = tmp_path
    for name in ["aaaaaaaaaa", "bbbbbbbbbb", "cccccccccc", "dddddddddd"]:
        deep_dir = deep_dir / name
    deep_dir.mkdir(parents=True)
    target = deep_dir / "file.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        # truncated label may include ellipsis; copy must be raw rel path
        await pilot.click("#file-view-path")
        await pilot.pause()
        assert spy.calls == [str(target.relative_to(tmp_path))]
        # 省略文字 "..." がコピー文字列に混入していないこと
        assert "..." not in spy.calls[0]


async def test_titlebar_flash_class_applied_on_copy(tmp_path: Path) -> None:
    """コピー成功直後に titlebar に flash クラスが付く。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause()
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert titlebar.has_class("file-view-titlebar--copied")


async def test_titlebar_flash_class_removed_after_timeout(tmp_path: Path) -> None:
    """0.7s 待機で flash クラスが外れている。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause()
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert titlebar.has_class("file-view-titlebar--copied")
        await pilot.pause(0.7)
        assert not titlebar.has_class("file-view-titlebar--copied")


async def test_no_flash_class_when_noop(tmp_path: Path) -> None:
    """未ロード時クリックではクラスが付与されない。"""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        await pilot.click("#file-view-path")
        await pilot.pause()
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert not titlebar.has_class("file-view-titlebar--copied")


async def test_rapid_reclick_resets_timer(tmp_path: Path) -> None:
    """600ms 以内の再クリックで最初のタイマーが stop され、最後のクリックから 0.6s 後に外れる挙動。"""  # noqa: E501
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        await pilot.click("#file-view-path")
        await pilot.pause(0.3)  # まだ 0.6s 経っていない
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert titlebar.has_class("file-view-titlebar--copied")
        # 再クリック → タイマーが差し替わる
        await pilot.click("#file-view-path")
        await pilot.pause(0.4)  # 累積 0.7s だが、最後のクリックから 0.4s
        # 最初のクリックから 0.6s 経過しているのに、まだ class は付いている
        assert titlebar.has_class("file-view-titlebar--copied")
        await pilot.pause(0.3)  # 最後のクリックから合計 0.7s
        assert not titlebar.has_class("file-view-titlebar--copied")
        # コピー自体は 2 回呼ばれている
        assert len(spy.calls) == 2


async def test_static_widget_imported() -> None:
    """import smoke (used by other tests)."""
    assert Static is not None
