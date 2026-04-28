"""TASK-003 (click-to-copy-path): FileViewPane × AnnotatedTextArea 配線テスト.

🔵 PRD §5.2 F-2 - gutter クリックで ``path:line`` がクリップボードへ
コピーされ、F-3 の titlebar フラッシュも発火することを検証する。

依存:
- 001: ``FileViewPane._copy_path_to_clipboard(suffix)`` / ``_flash_titlebar``
- 002: ``AnnotatedTextArea.LineNumberClicked`` Message と on_click ハンドラ
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.containers import Horizontal
from textual.widgets.text_area import Selection

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from tests.test_file_view_pane import FakeFileIO, _CopySpy, _make_content

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


async def test_gutter_click_copies_path_with_line_suffix(tmp_path: Path) -> None:
    """🔵 ファイルロード後 gutter クリックで `<rel>:<line>` がコピーされる."""
    target = tmp_path / "sub" / "file.txt"
    target.parent.mkdir()
    target.write_text("line1\nline2\nline3\nline4\n")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "line1\nline2\nline3\nline4\n")}
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test(size=(80, 24)) as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        ta.scroll_to(x=0, y=0, animate=False)
        ta.selection = Selection((0, 0), (0, 0))
        await pilot.pause()

        # gutter (x=0) を Y=1 でクリック → 1-origin で 2 行目
        await pilot.click("#text-area", offset=(0, 1))
        await pilot.pause()

        rel = str(target.relative_to(tmp_path))
        assert spy.calls == [f"{rel}:2"]


async def test_gutter_click_applies_flash_class(tmp_path: Path) -> None:
    """🔵 gutter クリック成功時に titlebar の `--copied` クラスが付く (F-3 統合)."""
    target = tmp_path / "a.txt"
    target.write_text("line1\nline2\n")
    fio = FakeFileIO(content_map={target: _make_content(target, "line1\nline2\n")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test(size=(80, 24)) as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        ta.scroll_to(x=0, y=0, animate=False)
        ta.selection = Selection((0, 0), (0, 0))
        await pilot.pause()

        await pilot.click("#text-area", offset=(0, 0))
        await pilot.pause()

        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert titlebar.has_class("file-view-titlebar--copied")
        assert len(spy.calls) == 1


async def test_gutter_click_noop_when_no_file_loaded(tmp_path: Path) -> None:
    """🔵 ファイル未ロード時の gutter クリックは copy_to_clipboard を呼ばず、
    flash クラスも付与されない (`_copy_path_to_clipboard` の早期 return)."""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test(size=(80, 24)) as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        ta.scroll_to(x=0, y=0, animate=False)
        ta.selection = Selection((0, 0), (0, 0))
        await pilot.pause()

        await pilot.click("#text-area", offset=(0, 0))
        await pilot.pause()

        assert spy.calls == []
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert not titlebar.has_class("file-view-titlebar--copied")


async def test_gutter_click_with_multi_line_selection_copies_range(
    tmp_path: Path,
) -> None:
    """🔵 複数行選択中の gutter クリックは `<rel>:S-E` 形式 (002 と 001 の連結)."""
    target = tmp_path / "multi.txt"
    target.write_text("line1\nline2\nline3\nline4\n")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "line1\nline2\nline3\nline4\n")}
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test(size=(80, 24)) as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        ta.scroll_to(x=0, y=0, animate=False)
        # 1 行目先頭 (0,0) → 3 行目先頭 (2,0): 1-origin で行 1 と 3
        ta.selection = Selection((0, 0), (2, 0))
        await pilot.pause()

        await pilot.click("#text-area", offset=(0, 0))
        await pilot.pause()

        rel = str(target.relative_to(tmp_path))
        assert spy.calls == [f"{rel}:1-3"]


async def test_body_click_does_not_copy_and_moves_cursor(tmp_path: Path) -> None:
    """🔵 本文 (x = gutter_width + 1) クリックでは copy_to_clipboard が呼ばれず、
    TextArea のカーソルが移動する (002 の event.stop 分岐との回帰)."""
    target = tmp_path / "body.txt"
    target.write_text("line1\nline2\nline3\nline4\n")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "line1\nline2\nline3\nline4\n")}
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
    async with app.run_test(size=(80, 24)) as pilot:
        spy = _CopySpy()
        pilot.app.copy_to_clipboard = spy  # type: ignore[attr-defined]
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", AnnotatedTextArea)
        ta.scroll_to(x=0, y=0, animate=False)
        ta.selection = Selection((0, 0), (0, 0))
        await pilot.pause()
        gutter_width = int(ta.gutter_width)
        assert gutter_width > 0

        before = ta.selection

        # 本文領域内 (gutter_width + 1, Y=2) をクリック
        await pilot.click("#text-area", offset=(gutter_width + 1, 2))
        await pilot.pause()

        # コピーは発火しない
        assert spy.calls == []
        # flash クラスも付かない
        titlebar = pane.query_one("#file-view-titlebar", Horizontal)
        assert not titlebar.has_class("file-view-titlebar--copied")
        # 本文クリックでカーソル位置が変わっている (selection は新しい位置を指す)
        assert ta.selection != before
