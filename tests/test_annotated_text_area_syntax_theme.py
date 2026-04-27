"""AnnotatedTextArea のシンタックス配色テーマが適用されることを検証する.

🔵 Intent: TextArea のデフォルト ``theme='css'`` のままだと、tcss にハイライト用
クラスを定義していない本プロジェクトでは view ペインが一色表示になる。
アプリのダーク/ライト状態に応じて Textual 組込のシンタックステーマ
(``vscode_dark`` / ``github_light``) が適用されることを担保する。
"""

from __future__ import annotations

from pathlib import Path

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea


async def test_syntax_theme_applied_on_mount_dark(tmp_path: Path) -> None:
    """🔵 ダークテーマ起動時は ``vscode_dark`` が適用される。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        # 明示的にダークテーマへ揃える。
        app.theme = "textual-dark"
        await pilot.pause()
        ta = pilot.app.query_one(AnnotatedTextArea)
        assert ta.theme != "css"
        assert ta.theme == "vscode_dark"


async def test_syntax_theme_follows_light_theme(tmp_path: Path) -> None:
    """🔵 ライトテーマに切り替えると ``github_light`` に追従する。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        app.theme = "textual-light"
        await pilot.pause()
        ta = pilot.app.query_one(AnnotatedTextArea)
        assert ta.theme == "github_light"
