"""Tests for `_ExplorerTree.render_label` git status colorization (TASK-005).

PRD: tree-git-status-color §5.3 / FR-05.

`_ExplorerTree.render_label` は親実装が返す `Text` に対して
`_status_map` / `_dirty_dirs` を引き、ヒットすれば対応する component class
の Rich `Style` を `text.stylize` で全域に適用する。
本テストは pilot を起動して `_ExplorerTree` の `render_label` を直接呼び、
返値 `Text` の spans に期待 Style が含まれることをアサートする。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rich.style import Style

from aidd_fv.commands.tui_app import (
    _GIT_DIR_DIRTY_CLASS,
    _GIT_STATUS_CLASS,
    TuiApp,
    _ExplorerTree,
)
from aidd_fv.services.git_info import StatusCode

pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


def _spans_contain_style(text: object, expected: Style) -> bool:
    # 🔵 Intent: Text.stylize は spans に Span(start, end, style) を追加する。
    # `expected` Style そのものが span.style と一致するケースを許容する。
    spans = getattr(text, "spans", [])
    for span in spans:
        if span.style == expected:
            return True
    return False


async def _get_tree_and_node_for_path(
    pilot: object, target: Path
) -> tuple[_ExplorerTree, object]:
    """🔵 Intent: pilot から `_ExplorerTree` を取り、`target` (ファイル or
    ディレクトリ) に対応するノードをルート展開後に探索して返すヘルパー。
    DirectoryTree の root.children は最初の expand で初期化される。"""
    tree = pilot.app.query_one("#tree", _ExplorerTree)
    tree.root.expand()
    await pilot.pause()
    # children を平らに走査 (1 階層で十分: テストは tmp_path 直下を対象)
    target_resolved = target.resolve()
    for child in tree.root.children:
        if child.data is None:
            continue
        if Path(child.data.path).resolve() == target_resolved:
            return tree, child
    raise AssertionError(f"node for {target} not found in tree")


@pytest.mark.parametrize(
    ("code", "class_name"),
    [
        ("untracked", "directory-tree--git-untracked"),
        ("modified", "directory-tree--git-modified"),
        ("staged", "directory-tree--git-staged"),
        ("deleted", "directory-tree--git-deleted"),
        ("renamed", "directory-tree--git-renamed"),
        ("conflict", "directory-tree--git-conflict"),
    ],
)
async def test_render_label_applies_file_status_class(
    tmp_path: Path, code: StatusCode, class_name: str
) -> None:
    target = tmp_path / "sample.txt"
    target.write_text("x")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree, node = await _get_tree_and_node_for_path(pilot, target)
        tree._status_map = {target.resolve(): code}
        tree._dirty_dirs = set()
        text = tree.render_label(node, Style(), Style())
        expected = tree.get_component_rich_style(class_name)
        assert _spans_contain_style(text, expected), (
            f"expected style for {class_name} not found in spans={text.spans!r}"
        )
        # 🔵 sanity: モジュール定数とクラス名対応が一致する。
        assert _GIT_STATUS_CLASS[code] == class_name


async def test_render_label_applies_dir_dirty_class(tmp_path: Path) -> None:
    sub = tmp_path / "subdir"
    sub.mkdir()
    (sub / "inside.txt").write_text("y")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree, node = await _get_tree_and_node_for_path(pilot, sub)
        tree._status_map = {}
        tree._dirty_dirs = {sub.resolve()}
        text = tree.render_label(node, Style(), Style())
        expected = tree.get_component_rich_style(_GIT_DIR_DIRTY_CLASS)
        assert _spans_contain_style(text, expected)


async def test_render_label_no_match_does_not_apply_git_class(
    tmp_path: Path,
) -> None:
    target = tmp_path / "clean.txt"
    target.write_text("clean")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree, node = await _get_tree_and_node_for_path(pilot, target)
        tree._status_map = {}
        tree._dirty_dirs = set()
        text = tree.render_label(node, Style(), Style())
        # 🔵 git 用 class の style は spans に現れない。
        for class_name in [
            *_GIT_STATUS_CLASS.values(),
            _GIT_DIR_DIRTY_CLASS,
        ]:
            git_style = tree.get_component_rich_style(class_name)
            assert not _spans_contain_style(text, git_style), (
                f"unexpected git style {class_name} found in {text.spans!r}"
            )


async def test_render_label_colors_untracked_directory(tmp_path: Path) -> None:
    # 🔵 Bug regression: `git status --porcelain` は新規ディレクトリを
    # `?? newdir/` のように 1 行で報告する。`_status_map` のキーが
    # ディレクトリそのものになるケースで色が付かない不具合を防ぐ。
    sub = tmp_path / "newdir"
    sub.mkdir()
    (sub / "inside.txt").write_text("y")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree, node = await _get_tree_and_node_for_path(pilot, sub)
        tree._status_map = {sub.resolve(): "untracked"}
        tree._dirty_dirs = set()
        tree._root_resolved = tmp_path.resolve()
        text = tree.render_label(node, Style(), Style())
        expected = tree.get_component_rich_style(_GIT_STATUS_CLASS["untracked"])
        assert _spans_contain_style(text, expected)


async def test_render_label_propagates_untracked_dir_to_children(
    tmp_path: Path,
) -> None:
    # 🔵 Bug regression: porcelain は untracked dir 配下のファイルを列挙
    # しないため、子ノードにも untracked 色を伝播させる必要がある。
    sub = tmp_path / "newdir"
    sub.mkdir()
    inner = sub / "inside.txt"
    inner.write_text("y")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        tree.root.expand()
        await pilot.pause()
        # 子ノード (newdir) を展開し、その配下のファイルノードを取得する。
        sub_resolved = sub.resolve()
        sub_node = None
        for child in tree.root.children:
            if child.data is None:
                continue
            if Path(child.data.path).resolve() == sub_resolved:
                sub_node = child
                break
        assert sub_node is not None
        sub_node.expand()
        await pilot.pause()
        inner_resolved = inner.resolve()
        file_node = None
        for child in sub_node.children:
            if child.data is None:
                continue
            if Path(child.data.path).resolve() == inner_resolved:
                file_node = child
                break
        assert file_node is not None
        tree._status_map = {sub_resolved: "untracked"}
        tree._dirty_dirs = set()
        tree._root_resolved = tmp_path.resolve()
        text = tree.render_label(file_node, Style(), Style())
        expected = tree.get_component_rich_style(_GIT_STATUS_CLASS["untracked"])
        assert _spans_contain_style(text, expected)


async def test_render_label_colors_directory_directly_in_status_map(
    tmp_path: Path,
) -> None:
    # 🔵 Bug regression: submodule 等で porcelain がディレクトリパスに
    # `M` 等の status を付けて返すケース。`_status_map` 直接ヒットを
    # ディレクトリでも適用する。
    sub = tmp_path / "submod"
    sub.mkdir()
    (sub / ".keep").write_text("")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree, node = await _get_tree_and_node_for_path(pilot, sub)
        tree._status_map = {sub.resolve(): "modified"}
        tree._dirty_dirs = set()
        tree._root_resolved = tmp_path.resolve()
        text = tree.render_label(node, Style(), Style())
        expected = tree.get_component_rich_style(_GIT_STATUS_CLASS["modified"])
        assert _spans_contain_style(text, expected)


async def test_render_label_returns_parent_text_when_data_is_none(
    tmp_path: Path,
) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        # ルート以外で data が None のノードを直接検証するのは難しいため、
        # ルートノード自体を検査する: ルートの data は DirEntry を持つので、
        # 仮想的に data=None 相当に退避し None 化して挙動を検証する。
        original = tree.root.data
        tree.root.data = None
        try:
            text = tree.render_label(tree.root, Style(), Style())
        finally:
            tree.root.data = original
        # git class style はいずれも適用されない。
        for class_name in [
            *_GIT_STATUS_CLASS.values(),
            _GIT_DIR_DIRTY_CLASS,
        ]:
            git_style = tree.get_component_rich_style(class_name)
            assert not _spans_contain_style(text, git_style)
