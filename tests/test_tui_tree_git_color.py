"""Pilot 統合テスト: tree の色付けと Ctrl+G リフレッシュ (TASK-007).

本ファイルは tree-git-status-color プラン §FR-05 / FR-03 を
`textual.pilot.Pilot` 経由でエンドツーエンドに検証する。

各テストは一時 git リポジトリ上で `TuiApp` を起動し、`_ExplorerTree` の
`render_label` が返す `Text` の spans に期待 component class の Rich Style が
含まれることをアサートする。Ctrl+G 押下で `_status_map` が再計算されること、
非 git ディレクトリで起動してもクラッシュしないことも検証する。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from rich.style import Style as RichStyle
from rich.text import Text

from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree


# ---------------------------------------------------------------------------
# git env helper (DRY 違反を許容: conftest._git_env は private)
# ---------------------------------------------------------------------------


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _run_git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        env=_git_env(),
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def git_repo_full(tmp_path: Path) -> Path:
    """🔵 Intent: 全種類のステータス (clean / untracked / modified / staged /
    deleted / renamed / sub-dir dirty) を含む git リポジトリを構築する。"""
    repo = tmp_path
    _run_git(["init", "-b", "main"], repo)

    # 初期コミット対象ファイル群
    (repo / "clean.txt").write_text("clean\n")
    (repo / "modified.txt").write_text("orig\n")
    (repo / "staged.txt").write_text("orig\n")
    (repo / "deleted.txt").write_text("delete me\n")
    (repo / "renamed-old.txt").write_text("rename me\n")
    sub = repo / "sub"
    sub.mkdir()
    (sub / "clean.txt").write_text("sub clean\n")
    (sub / "dirty.txt").write_text("sub orig\n")

    _run_git(["add", "-A"], repo)
    _run_git(["commit", "-m", "init"], repo)

    # 差分を生成
    # untracked
    (repo / "new.txt").write_text("new\n")
    # modified (work tree のみ変更)
    (repo / "modified.txt").write_text("changed\n")
    # staged (変更 + git add)
    (repo / "staged.txt").write_text("staged change\n")
    _run_git(["add", "staged.txt"], repo)
    # deleted (git rm)
    _run_git(["rm", "deleted.txt"], repo)
    # renamed (git mv)
    _run_git(["mv", "renamed-old.txt", "renamed-new.txt"], repo)
    # sub/dirty.txt を modified に
    (sub / "dirty.txt").write_text("sub changed\n")

    return repo


@pytest.fixture
def git_repo_with_conflict(tmp_path: Path) -> Path:
    """🔵 Intent: マージ衝突 (UU) を含む git リポジトリを構築する。"""
    repo = tmp_path
    _run_git(["init", "-b", "main"], repo)
    target = repo / "conflict.txt"
    target.write_text("base\n")
    _run_git(["add", "conflict.txt"], repo)
    _run_git(["commit", "-m", "base"], repo)

    # branch a
    _run_git(["checkout", "-b", "feature-a"], repo)
    target.write_text("a-side\n")
    _run_git(["commit", "-am", "a"], repo)

    # branch b from main
    _run_git(["checkout", "main"], repo)
    _run_git(["checkout", "-b", "feature-b"], repo)
    target.write_text("b-side\n")
    _run_git(["commit", "-am", "b"], repo)

    # マージで衝突発生 (戻り値 != 0 でも例外を出さない)
    subprocess.run(
        ["git", "merge", "feature-a"],
        cwd=repo,
        capture_output=True,
        env=_git_env(),
    )
    return repo


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def has_git_class_style(text: Text, tree: _ExplorerTree, class_name: str) -> bool:
    """🔵 Intent: text.spans に target 用 component class Style が含まれるか。"""
    target = tree.get_component_rich_style(class_name)
    return any(span.style == target for span in text.spans)


async def _expand_all(pilot: object, tree: _ExplorerTree) -> None:
    """🔵 Intent: tree を展開して子ノードを populate させる。"""
    tree.root.expand()
    await pilot.pause()
    # サブディレクトリも展開
    for child in list(tree.root.children):
        if child.data is None:
            continue
        if Path(child.data.path).is_dir():
            child.expand()
    await pilot.pause()


def _find_node(tree: _ExplorerTree, target: Path) -> object | None:
    """🔵 Intent: tree 全体を再帰的に走査して target に対応するノードを返す。"""
    target_resolved = target.resolve()

    def walk(node: object) -> object | None:
        children = getattr(node, "children", []) or []
        for child in children:
            if child.data is not None:
                if Path(child.data.path).resolve() == target_resolved:
                    return child
            found = walk(child)
            if found is not None:
                return found
        return None

    return walk(tree.root)


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------


async def test_untracked_color_applied(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        node = _find_node(tree, repo / "new.txt")
        assert node is not None, "new.txt node not found"
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-untracked")


async def test_modified_color_applied(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        node = _find_node(tree, repo / "modified.txt")
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-modified")


async def test_staged_color_applied(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        node = _find_node(tree, repo / "staged.txt")
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-staged")


async def test_deleted_color_applied(git_repo_full: Path) -> None:
    # 🔵 Intent: deleted ファイルは作業ツリーに存在しないため tree ノードに
    # 現れない。よって _status_map にエントリが存在することのみ検証する。
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        deleted_path = (repo / "deleted.txt").resolve()
        assert tree._status_map.get(deleted_path) == "deleted"


async def test_renamed_color_applied(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        node = _find_node(tree, repo / "renamed-new.txt")
        # renamed の status_map 反映を確認
        renamed_path = (repo / "renamed-new.txt").resolve()
        assert tree._status_map.get(renamed_path) == "renamed"
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-renamed")


async def test_conflict_color_applied(git_repo_with_conflict: Path) -> None:
    repo = git_repo_with_conflict.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        conflict_path = (repo / "conflict.txt").resolve()
        # sanity: status_map に conflict が反映されていること
        assert tree._status_map.get(conflict_path) == "conflict"
        node = _find_node(tree, repo / "conflict.txt")
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-conflict")


async def test_dir_dirty_color_applied(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        sub_path = (repo / "sub").resolve()
        # sanity: dirty_dirs に sub/ が含まれる (sub/dirty.txt が modified)
        assert sub_path in tree._dirty_dirs
        node = _find_node(tree, repo / "sub")
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        assert has_git_class_style(text, tree, "directory-tree--git-dir-dirty")


async def test_clean_file_no_color(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await _expand_all(pilot, tree)
        node = _find_node(tree, repo / "clean.txt")
        assert node is not None
        text = tree.render_label(node, RichStyle(), RichStyle())
        # 🔵 7 つの git class いずれの style も spans に存在しない
        for class_name in [
            "directory-tree--git-untracked",
            "directory-tree--git-modified",
            "directory-tree--git-staged",
            "directory-tree--git-deleted",
            "directory-tree--git-renamed",
            "directory-tree--git-conflict",
            "directory-tree--git-dir-dirty",
        ]:
            assert not has_git_class_style(text, tree, class_name), (
                f"unexpected git class {class_name} on clean.txt"
            )


async def test_ctrl_g_refreshes_status_map(git_repo_full: Path) -> None:
    repo = git_repo_full.resolve()
    app = TuiApp(root_path=repo, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        # 起動直後: clean.txt は status_map に無い
        clean_path = (repo / "clean.txt").resolve()
        assert clean_path not in tree._status_map

        # work tree で clean.txt を変更 → modified になる
        (repo / "clean.txt").write_text("now changed\n")

        # Ctrl+G でリフレッシュ
        await pilot.press("ctrl+g")
        await pilot.pause()

        assert tree._status_map.get(clean_path) == "modified"


async def test_non_git_dir_no_crash(tmp_path: Path) -> None:
    # 🔵 Intent: git init していないディレクトリでも _status_map は空のままで
    # 例外を投げず正常に起動する。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        assert tree._status_map == {}
        assert tree._dirty_dirs == set()
