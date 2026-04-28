"""TuiApp の SearchResultPanel.Jump ハンドラのテスト (auto-search-on-select task 010)。

🔵 Intent: PRD F7 - SearchResultPanel.Jump メッセージを TuiApp が受け、
ExplorerTree の選択を該当ファイルへ移動 + FileViewPane の View タブを開き、
line 指定があれば AnnotatedTextArea.cursor_location を行頭に設定する。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel

pytestmark = pytest.mark.xdist_group("textual_tui_app_a")


async def _mount_search_panel(app: TuiApp, root: Path) -> SearchResultPanel:
    """🟡 ad-hoc に SearchResultPanel を root 要素として mount するヘルパ。

    Jump メッセージは widget から bubble して App ハンドラへ届く必要がある。
    既存 layout は影響を与えないよう App 直下に追加する。
    """
    panel = SearchResultPanel(root=root, id="search-result-test")
    await app.mount(panel)
    return panel


async def test_jump_filename_hit_opens_view_and_selects_tree(
    tmp_git_repo: Path,
) -> None:
    """🔵 FileNameHit ジャンプ: ExplorerTree が target を select、View タブが開く。"""
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        panel.post_message(SearchResultPanel.Jump(target.resolve(), None))
        # bubble + reveal_path のための非同期タスク完了を待つ。
        for _ in range(8):
            await pilot.pause()

        # current_path が更新されている。
        assert app.current_path is not None
        assert app.current_path.resolve() == target.resolve()

        # FileViewPane の view タブが active であること。
        pane = app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        assert tabs.active == "view-tab"

        # ExplorerTree の cursor_node が target を指す。
        tree = app.query_one(_ExplorerTree)
        assert tree.cursor_node is not None
        assert tree.cursor_node.data is not None
        assert Path(tree.cursor_node.data.path).resolve() == target.resolve()


async def test_jump_grep_hit_moves_cursor(tmp_git_repo: Path) -> None:
    """🔵 GrepHit (line=2): cursor_location == (1, 0) になる。"""
    target = tmp_git_repo / "hello.py"
    target.write_text("line1\nline2\nline3\n")

    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        panel.post_message(SearchResultPanel.Jump(target.resolve(), 2))
        for _ in range(8):
            await pilot.pause()

        pane = app.query_one(FileViewPane)
        text_area = pane.query_one("#text-area", AnnotatedTextArea)
        assert text_area.cursor_location == (1, 0)


async def test_jump_grep_hit_clamps_overflow_line(tmp_git_repo: Path) -> None:
    """🔵 line がファイル行数を超える場合は最終行にクランプ。"""
    target = tmp_git_repo / "hello.py"
    target.write_text("a\nb\nc\n")  # 4 行 (末尾 newline で空行 1)

    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        panel.post_message(SearchResultPanel.Jump(target.resolve(), 9999))
        for _ in range(8):
            await pilot.pause()

        pane = app.query_one(FileViewPane)
        text_area = pane.query_one("#text-area", AnnotatedTextArea)
        last_row = max(0, text_area.document.line_count - 1)
        assert text_area.cursor_location == (last_row, 0)


async def test_jump_missing_path_silent(tmp_git_repo: Path) -> None:
    """🔵 存在しないファイル: 例外を出さず何もしない (current_path 不変)。"""
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        before_path = app.current_path
        missing = tmp_git_repo / "no_such_file.py"
        panel.post_message(SearchResultPanel.Jump(missing, None))
        for _ in range(4):
            await pilot.pause()

        assert app.current_path == before_path


async def test_jump_already_open_still_moves_cursor(tmp_git_repo: Path) -> None:
    """🔵 既に開いている path でも line 移動は実行される。"""
    target = tmp_git_repo / "hello.py"
    target.write_text("a\nb\nc\nd\n")

    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        # 1 回目: 既に開いた状態にする。
        app.current_path = target
        for _ in range(4):
            await pilot.pause()

        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        panel.post_message(SearchResultPanel.Jump(target.resolve(), 3))
        for _ in range(8):
            await pilot.pause()

        pane = app.query_one(FileViewPane)
        text_area = pane.query_one("#text-area", AnnotatedTextArea)
        assert text_area.cursor_location == (2, 0)


async def test_jump_message_bubbles_to_app(tmp_git_repo: Path) -> None:
    """🔵 SearchResultPanel.Jump が panel から bubble して TuiApp で受信される。

    on_search_result_panel_jump 内で current_path が更新されることで
    間接的にハンドラ到達を確認する。
    """
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = await _mount_search_panel(app, tmp_git_repo)
        await pilot.pause()

        # post_message から bubble 経路 (panel → app) で届くことを確認。
        panel.post_message(SearchResultPanel.Jump(target.resolve(), None))
        for _ in range(8):
            await pilot.pause()

        assert app.current_path is not None
        assert app.current_path.resolve() == target.resolve()
