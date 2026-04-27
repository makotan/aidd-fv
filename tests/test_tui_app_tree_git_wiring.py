"""TuiApp wiring tests for _ExplorerTree.refresh_git_status (TASK-006).

3 経路 (on_mount / action_refresh_git / on_file_view_pane_saved) で
`_ExplorerTree.refresh_git_status` が呼ばれることを検証する (FR-03)。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from aidd_fv.commands.tui_app import TuiApp, _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from tests.conftest import make_git_repo

pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


@pytest.fixture
def dirty_git_repo(tmp_path: Path) -> Path:
    """🔵 Intent: tracked + modified ファイルを持つ git リポを構築する。"""
    repo = make_git_repo(tmp_path, {"tracked.txt": "initial\n"})
    # 🔵 modified にする
    (repo / "tracked.txt").write_text("changed\n", encoding="utf-8")
    # 🔵 untracked も追加して status_map が確実に非空になるようにする
    (repo / "untracked.txt").write_text("new\n", encoding="utf-8")
    return repo


async def test_on_mount_populates_status_map_in_real_git_repo(
    dirty_git_repo: Path,
) -> None:
    # 🔵 Intent: 実 git リポで起動した直後、_status_map が空でないこと。
    app = TuiApp(root_path=dirty_git_repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one(_ExplorerTree)
        assert tree._status_map != {}
        # 🔵 modified と untracked のいずれかがマップに入っているはず
        names = {p.name for p in tree._status_map.keys()}
        assert "tracked.txt" in names or "untracked.txt" in names


async def test_on_mount_in_non_git_dir_does_not_raise(tmp_path: Path) -> None:
    # 🔵 Intent: 非 git ディレクトリで起動しても落ちず、_status_map が空のまま。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one(_ExplorerTree)
        assert tree._status_map == {}
        assert tree._dirty_dirs == set()


async def test_action_refresh_git_calls_tree_refresh_and_panel_refresh(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: Ctrl+G 経路で tree.refresh_git_status と
    # GitInfoPanel.refresh_status が両方呼ばれる。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one(_ExplorerTree)
        panel = app.query_one(GitInfoPanel)
        tree.refresh_git_status = Mock()  # type: ignore[method-assign]
        panel.refresh_status = Mock()  # type: ignore[method-assign]

        app.action_refresh_git()

        tree.refresh_git_status.assert_called_once()
        panel.refresh_status.assert_called_once()


async def test_on_file_view_pane_saved_calls_tree_refresh(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: FileViewPane.Saved 受信で tree.refresh_git_status が呼ばれる。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = app.query_one(_ExplorerTree)
        panel = app.query_one(GitInfoPanel)
        tree.refresh_git_status = Mock()  # type: ignore[method-assign]
        panel.refresh_status = Mock()  # type: ignore[method-assign]

        # 🔵 Saved メッセージを post して on_file_view_pane_saved を発火
        pane = app.query_one(FileViewPane)
        pane.post_message(FileViewPane.Saved())
        await pilot.pause()

        tree.refresh_git_status.assert_called_once()
        panel.refresh_status.assert_called_once()


def test_refresh_tree_git_status_silently_returns_when_tree_unmounted(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: compose 完了前 (run_test 外) は query_one が NoMatches 等で
    # 失敗するが、ヘルパは例外を投げず無音で return する。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    # 🔵 直接ヘルパを呼ぶ。app は run_test 外なので tree は未マウント。
    app._refresh_tree_git_status()  # 例外が出なければ OK
