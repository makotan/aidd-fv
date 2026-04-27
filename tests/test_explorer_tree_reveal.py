"""`_ExplorerTree.reveal_path` のスモークテスト (TASK-005)。

🔵 Intent: PRD §5.3.4 / FR-08。ルート → 子方向に段階展開して
最終ノードを `select_node` する best-effort 動作を検証する。
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult

from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree


class _TreeOnlyApp(App):
    """`_ExplorerTree` 単体をマウントするためのテスト用ミニ App。"""

    def __init__(self, root: Path) -> None:
        super().__init__()
        self._root = root

    def compose(self) -> ComposeResult:
        yield _ExplorerTree(str(self._root), show_hidden=False, id="tree")


async def test_reveal_path_basic_expands_and_selects(tmp_path: Path) -> None:
    # 🔵 基本ケース: a/b/c.txt まで段階展開して cursor が target を指す。
    (tmp_path / "a" / "b").mkdir(parents=True)
    target = tmp_path / "a" / "b" / "c.txt"
    target.write_text("x")

    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        tree.reveal_path(target.resolve())
        # 子ノードロードが worker 経由で行われるため、複数回 pause を挟んで
        # 各階層のロード完了を待つ。
        for _ in range(8):
            await pilot.pause()

        assert tree.cursor_node is not None
        assert tree.cursor_node.data is not None
        assert Path(tree.cursor_node.data.path).resolve() == target.resolve()

        # a と b ノードが is_expanded であること。
        a_node = _find_child_by_path(tree.root, (tmp_path / "a").resolve())
        assert a_node is not None
        assert a_node.is_expanded
        b_node = _find_child_by_path(a_node, (tmp_path / "a" / "b").resolve())
        assert b_node is not None
        assert b_node.is_expanded


async def test_reveal_path_missing_path_returns_silently(tmp_path: Path) -> None:
    # 🔵 存在しないパス: 例外なく static に return すること。
    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        # 例外が発生しないことを確認 (assertion 不要、raise が無ければ pass)。
        tree.reveal_path(tmp_path / "no" / "such" / "file")
        await pilot.pause()


async def test_reveal_path_outside_root_returns_silently(tmp_path: Path) -> None:
    # 🔵 ルート外のパス: 例外なく static にスキップすること。
    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        tree.reveal_path(Path("/etc/passwd"))
        await pilot.pause()


async def test_reveal_path_idempotent_when_already_expanded(tmp_path: Path) -> None:
    # 🔵 既に展開済み: 再度呼んでも cursor が正しく移動する。
    (tmp_path / "a" / "b").mkdir(parents=True)
    target = tmp_path / "a" / "b" / "c.txt"
    target.write_text("x")

    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        tree.reveal_path(target.resolve())
        # 子ノードロードが worker 経由で行われるため、複数回 pause を挟んで
        # 各階層のロード完了を待つ。
        for _ in range(8):
            await pilot.pause()
        # 一度別ノードに cursor を移動してから再度 reveal する。
        tree.select_node(tree.root)
        await pilot.pause()

        tree.reveal_path(target.resolve())
        # 子ノードロードが worker 経由で行われるため、複数回 pause を挟んで
        # 各階層のロード完了を待つ。
        for _ in range(8):
            await pilot.pause()

        assert tree.cursor_node is not None
        assert tree.cursor_node.data is not None
        assert Path(tree.cursor_node.data.path).resolve() == target.resolve()


def _find_child_by_path(node, target: Path):  # type: ignore[no-untyped-def]
    """テストヘルパ: TreeNode の children から target を線形検索する。"""
    for child in node.children:
        if child.data is None:
            continue
        if Path(child.data.path).resolve() == target:
            return child
    return None
