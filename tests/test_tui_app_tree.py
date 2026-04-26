"""DirectoryTree integration tests for TuiApp (TASK-007)."""

from __future__ import annotations

from pathlib import Path

from textual.widgets import DirectoryTree

from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree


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
