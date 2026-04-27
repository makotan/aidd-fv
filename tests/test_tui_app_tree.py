"""DirectoryTree integration tests for TuiApp (TASK-007)."""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import DirectoryTree

from aidd_fv.commands.tui_app import TuiApp, _ExplorerTree

pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


async def test_tui_app_has_directory_tree(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", DirectoryTree)
        assert tree is not None


def test_explorer_tree_filter_excludes_dotfiles_when_hidden_false(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: dotfile が show_hidden=False で除外されることを単体検証する。
    (tmp_path / ".hidden_file").write_text("secret")
    (tmp_path / "visible.txt").write_text("hello")
    tree = _ExplorerTree(str(tmp_path), show_hidden=False, id="tree")
    paths = list(tmp_path.iterdir())
    filtered = list(tree.filter_paths(paths))
    names = {p.name for p in filtered}
    assert "visible.txt" in names
    assert ".hidden_file" not in names


def test_explorer_tree_filter_includes_dotfiles_when_hidden_true(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: show_hidden=True のとき dotfile も含まれることを検証する。
    (tmp_path / ".hidden_file").write_text("secret")
    (tmp_path / "visible.txt").write_text("hello")
    tree = _ExplorerTree(str(tmp_path), show_hidden=True, id="tree")
    paths = list(tmp_path.iterdir())
    filtered = list(tree.filter_paths(paths))
    names = {p.name for p in filtered}
    assert "visible.txt" in names
    assert ".hidden_file" in names


def test_explorer_tree_set_show_hidden_toggles_filter(tmp_path: Path) -> None:
    # 🔵 Intent: set_show_hidden() でフラグが切り替わり、filter_paths が新しい値に
    # 従うことを単体検証する。reload() は実 widget が必要なため別の async テストで。
    tree = _ExplorerTree(str(tmp_path), show_hidden=False, id="tree")
    assert tree._show_hidden is False
    # 同値再代入は no-op（reload を呼ばない設計、ここでは挙動だけ確認）
    tree.set_show_hidden(False)
    assert tree._show_hidden is False
    # True 切替後は filter_paths が dotfile を除外しなくなる
    tree._show_hidden = True
    (tmp_path / ".secret").write_text("x")
    (tmp_path / "visible.txt").write_text("y")
    names = {p.name for p in tree.filter_paths(list(tmp_path.iterdir()))}
    assert ".secret" in names
    assert "visible.txt" in names


async def test_action_toggle_hidden_flips_show_hidden(tmp_path: Path) -> None:
    # 🔵 Intent: H キー押下相当の action_toggle_hidden で _show_hidden が反転し
    # _ExplorerTree 側のフラグも追従することを検証する。
    (tmp_path / ".secret").write_text("x")
    (tmp_path / "visible.txt").write_text("y")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        assert tree._show_hidden is False
        assert app._show_hidden is False
        app.action_toggle_hidden()
        await pilot.pause()
        assert app._show_hidden is True
        assert tree._show_hidden is True
        app.action_toggle_hidden()
        await pilot.pause()
        assert app._show_hidden is False
        assert tree._show_hidden is False


async def test_file_selected_updates_current_path(tmp_path: Path) -> None:
    # 🔵 Intent: DirectoryTree.FileSelected イベントを直接ハンドラに渡し、
    # current_path が更新されることを検証する。
    target = tmp_path / "sample.txt"
    target.write_text("hello")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", DirectoryTree)
        # Build a FileSelected event manually and dispatch via handler.
        # Note: node argument is required by Textual's Message.
        node = tree.root
        event = DirectoryTree.FileSelected(node=node, path=target)
        app.on_directory_tree_file_selected(event)
        await pilot.pause()
        assert app.current_path == target


async def test_empty_directory_root_does_not_raise(tmp_path: Path) -> None:
    # 🔵 Intent: 空ディレクトリでも例外なく起動できることを保証する。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        assert pilot.app.query_one("#tree", DirectoryTree) is not None


async def test_current_path_initial_is_none_then_path_after_select(
    tmp_path: Path,
) -> None:
    # 🔵 Intent: 初期値 None → 選択後 Path への遷移を検証する。
    target = tmp_path / "x.md"
    target.write_text("x")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        assert app.current_path is None
        tree = pilot.app.query_one("#tree", DirectoryTree)
        event = DirectoryTree.FileSelected(node=tree.root, path=target)
        app.on_directory_tree_file_selected(event)
        await pilot.pause()
        assert isinstance(app.current_path, Path)
