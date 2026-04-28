"""`tui_full_reload.collect_expanded_paths` のテスト (Plan tui-full-reload Task 002)。

🔵 Intent: PRD §6.1 タスク 2 — `_ExplorerTree` の展開ノードを列挙する純粋
ヘルパの挙動検証。Task 003 で reload 前スナップショットとして消費される。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from textual.app import App, ComposeResult

from aidd_fv.commands.tui_full_reload import collect_expanded_paths
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree

pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


class _TreeOnlyApp(App):
    """`_ExplorerTree` 単体をマウントするためのテスト用ミニ App。"""

    def __init__(self, root: Path) -> None:
        super().__init__()
        self._root = root

    def compose(self) -> ComposeResult:
        yield _ExplorerTree(str(self._root), show_hidden=False, id="tree")


def _find_child_by_path(node, target: Path):  # type: ignore[no-untyped-def]
    """テストヘルパ: TreeNode の children から target を線形検索する。"""
    for child in node.children:
        if child.data is None:
            continue
        if Path(child.data.path).resolve() == target:
            return child
    return None


async def test_collect_returns_empty_when_all_collapsed(tmp_path: Path) -> None:
    # 🔵 ルートのみ展開 (DirectoryTree default) ・配下が全て折り畳まれている状態。
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "c.txt").write_text("x")

    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        result = collect_expanded_paths(tree)
        # ルートは結果に含めず、子孫は折り畳み状態なので空。
        assert result == []


async def test_collect_returns_single_child_when_one_expanded(
    tmp_path: Path,
) -> None:
    # 🔵 ルート直下の子ディレクトリ 1 つを展開した状態。
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "c.txt").write_text("x")

    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        a_node = _find_child_by_path(tree.root, (tmp_path / "a").resolve())
        assert a_node is not None
        a_node.expand()
        for _ in range(4):
            await pilot.pause()

        result = collect_expanded_paths(tree)
        assert len(result) == 1
        assert result[0] == (tmp_path / "a").resolve()
        assert isinstance(result[0], Path)


async def test_collect_preserves_parent_before_child_invariant(
    tmp_path: Path,
) -> None:
    # 🔵 多階層展開: 親 → 子の順序で出現する不変条件を検証。
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "c.txt").write_text("x")

    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        # reveal_path で a → b まで段階展開させる。
        target = (tmp_path / "a" / "b" / "c.txt").resolve()
        tree.reveal_path(target)
        for _ in range(8):
            await pilot.pause()

        result = collect_expanded_paths(tree)
        a_path = (tmp_path / "a").resolve()
        b_path = (tmp_path / "a" / "b").resolve()

        assert a_path in result
        assert b_path in result
        # 親が子より先に来る不変条件。
        assert result.index(a_path) < result.index(b_path)
        # 全要素が Path 型。
        for p in result:
            assert isinstance(p, Path)


def test_collect_returns_empty_for_none_tree() -> None:
    # 🔵 tree が None なら空リストを返す (PRD で指定された防御的挙動)。
    assert collect_expanded_paths(None) == []  # type: ignore[arg-type]


def test_collect_skips_nodes_with_invalid_data() -> None:
    # 🔵 data.path が None / data 自体が None のノードは静かにスキップする。
    # Textual を起動せず、duck-typed な合成ツリーで挙動を検証する。
    valid_path = Path("/tmp/some/dir").resolve()

    leaf_with_path = SimpleNamespace(
        is_expanded=True,
        data=SimpleNamespace(path=str(valid_path)),
        children=[],
    )
    leaf_data_none = SimpleNamespace(
        is_expanded=True,
        data=None,
        children=[],
    )
    leaf_path_none = SimpleNamespace(
        is_expanded=True,
        data=SimpleNamespace(path=None),
        children=[],
    )
    # ルート (結果には含まれない)。
    root = SimpleNamespace(
        is_expanded=True,
        data=SimpleNamespace(path=str(Path("/tmp"))),
        children=[leaf_with_path, leaf_data_none, leaf_path_none],
    )
    fake_tree = SimpleNamespace(root=root)

    result = collect_expanded_paths(fake_tree)  # type: ignore[arg-type]
    # data.path が有効なノードのみが含まれる。ルートは除外。
    assert result == [valid_path]
    assert all(isinstance(p, Path) for p in result)
