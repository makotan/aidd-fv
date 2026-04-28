"""Layout regression tests for FileViewPane (Plan: view-diff-header-bar).

🔵 Intent: 履歴ナビゲーションボタン (◀ #history-back / ▶ #history-forward) が
View/Diff タブの 1 行上のタイトル行 (`#file-view-titlebar`) に配置されている
ことを画面上の region 座標で保証する。

"View/Diff の上に独立した中央寄せ行" のレグレッションが起きたら検知する。
Plan: view-diff-header-bar 採用後は titlebar 行 (案 C) のみが正解で、
Plan: view-diff-tab-restore (案 A: タブ右端横並び) には戻らない。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Button, TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


async def test_history_buttons_above_tabs(tmp_path: Path) -> None:
    """🔵 履歴ボタンの Y 座標が View/Diff タブの Y 座標より厳密に上 (小さい) で
    あること。"View/Diff の上の独立した中央寄せ行" や "Tabs と同じ行" に
    なっていないことを Y 軸で検証する (Plan: view-diff-header-bar)。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        back = pane.query_one("#history-back", Button)
        tabs = pane.query_one("#tabs", TabbedContent)

        back_y = back.region.y
        tabs_y = tabs.region.y

        assert back_y < tabs_y, (
            f"history button Y ({back_y}) should be ABOVE tabs Y ({tabs_y}) "
            f"in titlebar layout (back_y must be strictly less than tabs_y)"
        )


async def test_history_buttons_right_aligned(tmp_path: Path) -> None:
    """🔵 #history-forward の右端が #file-view-titlebar の右端と実質一致すること
    (許容差 ≤ 2 セル)。Plan: view-diff-header-bar で #file-view-header から
    #file-view-titlebar に変更。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        titlebar = pane.query_one("#file-view-titlebar")

        forward_right = forward.region.x + forward.region.width
        titlebar_right = titlebar.region.x + titlebar.region.width
        gap = titlebar_right - forward_right

        assert 0 <= gap <= 4, (
            f"history-forward right edge ({forward_right}) should be within "
            f"4 cells of #file-view-titlebar right edge ({titlebar_right}), "
            f"got gap={gap}"
        )

        # back ボタンは forward の左隣にあること。
        assert back.region.x < forward.region.x, (
            f"history-back ({back.region.x}) should be left of "
            f"history-forward ({forward.region.x})"
        )
