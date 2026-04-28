"""View/Diff タブ可視性レグレッションテスト (Plan: view-diff-tab-restore).

🔵 Intent: `FileViewPane` をマウントした状態で View / Diff タブの見出し行が
描画領域に存在し、`#history-buttons` と画面上で重ならないことを保証する。

Task 001 (Red): Plan: auto-search-on-select で導入された
`#file-view-header { layers: base nav }` + `#history-buttons { dock: top;
align: right top; width: 100%; }` 構成だとタブ見出し (Y=0) と nav レイヤーの
overlay が衝突して "タブが消えた" 状態になる。本テストは案 A (Horizontal
兄弟構成) 採用後 (Task 002 + 003 完了後) に Green に転じる。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Button, TabPane, TabbedContent, Tabs

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


async def test_tabs_widget_is_visible(tmp_path: Path) -> None:
    """🔵 TabbedContent 内部の Tabs widget が可視幅 (≥ 8 セル) を確保する。

    "View" + "Diff" のラベル合計幅 (約 8〜10 セル) を最低限描画できる必要が
    ある。layers/dock オーバーレイで上書きされて 0 に潰れていないことを検知。
    """
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs_widget = tabs.query_one(Tabs)
        assert tabs_widget.region.width >= 8, (
            f"Tabs widget region.width={tabs_widget.region.width} expected >= 8 "
            "(View + Diff ラベル合計幅以上)"
        )
        assert tabs_widget.region.height >= 1, (
            f"Tabs widget region.height={tabs_widget.region.height} expected >= 1 "
            "(高さがゼロに潰れていないこと)"
        )


async def test_tabs_and_history_do_not_overlap(tmp_path: Path) -> None:
    """🔵 Tabs widget の region と #history-back / #history-forward の region が
    重ならないこと。Plan: view-diff-header-bar (案 C / titlebar 行) では
    titlebar が tabs の 1 行上に配置されるため、Y 軸非重複 (strict) で達成
    される。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs_widget = tabs.query_one(Tabs)
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)

        # Plan: view-diff-header-bar — titlebar は tabs の 1 行上。
        # 履歴ボタンは titlebar 内にあるので Y 軸で strict に上 (<) で
        # 重ならないことを保証する。
        tabs_y = tabs_widget.region.y
        for btn, name in ((back, "history-back"), (forward, "history-forward")):
            assert btn.region.y < tabs_y, (
                f"{name} region.y ({btn.region.y}) should be ABOVE "
                f"Tabs widget region.y ({tabs_y}) (titlebar-row layout)"
            )


async def test_view_and_diff_tab_panes_exist(tmp_path: Path) -> None:
    """🔵 #tabs 内に view-tab / diff-tab の TabPane がそれぞれ存在する。

    構造的退行 (compose 変更ミスで TabPane が消える) を検知する。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        view_pane = tabs.query_one("#view-tab", TabPane)
        diff_pane = tabs.query_one("#diff-tab", TabPane)
        assert view_pane is not None
        assert diff_pane is not None
