"""_ExplorerTree git status state tests (TASK-004 of tree-git-status-color)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import pytest

from aidd_fv.commands.tui_app import _ExplorerTree
from aidd_fv.commands.widgets import explorer_tree as explorer_tree_module

pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


# 🔵 Intent: refresh_git_status の単体検証では Textual の App コンテキストが
# 不要となるよう、refresh() をクラス属性レベルで Mock 化する。
@pytest.fixture
def explorer_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _ExplorerTree:
    monkeypatch.setattr(_ExplorerTree, "refresh", Mock())
    return _ExplorerTree(str(tmp_path), show_hidden=False, id="tree")


def test_component_classes_include_seven_git_classes() -> None:
    # 🔵 Intent: Git 用 7 個の component class が COMPONENT_CLASSES に含まれる。
    expected = {
        "directory-tree--git-untracked",
        "directory-tree--git-modified",
        "directory-tree--git-staged",
        "directory-tree--git-deleted",
        "directory-tree--git-renamed",
        "directory-tree--git-conflict",
        "directory-tree--git-dir-dirty",
    }
    assert expected.issubset(_ExplorerTree.COMPONENT_CLASSES)


def test_initial_status_map_and_dirty_dirs_are_empty(
    explorer_tree: _ExplorerTree,
) -> None:
    # 🔵 Intent: インスタンス生成直後は内部キャッシュが空であること。
    assert explorer_tree._status_map == {}
    assert explorer_tree._dirty_dirs == set()


def test_refresh_git_status_calls_get_status_map_with_resolved_cwd(
    explorer_tree: _ExplorerTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: get_status_map が tree.path (resolve 済み) で 1 回呼ばれる。
    mock_get = Mock(return_value={})
    mock_compute = Mock(return_value=set())
    monkeypatch.setattr(explorer_tree_module, "get_status_map", mock_get)
    monkeypatch.setattr(explorer_tree_module, "compute_dirty_dirs", mock_compute)

    explorer_tree.refresh_git_status()

    mock_get.assert_called_once_with(tmp_path.resolve())


def test_refresh_git_status_assigns_status_map(
    explorer_tree: _ExplorerTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: get_status_map の返り値が _status_map に反映される。
    sample_path = (tmp_path / "a.txt").resolve()
    fake_status: dict[Path, str] = {sample_path: "modified"}
    monkeypatch.setattr(
        explorer_tree_module, "get_status_map", Mock(return_value=fake_status)
    )
    monkeypatch.setattr(
        explorer_tree_module, "compute_dirty_dirs", Mock(return_value=set())
    )

    explorer_tree.refresh_git_status()

    assert explorer_tree._status_map == fake_status


def test_refresh_git_status_calls_compute_dirty_dirs_with_status_and_root(
    explorer_tree: _ExplorerTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: compute_dirty_dirs が _status_map と root=tree.path で呼ばれる。
    sample_path = (tmp_path / "b.txt").resolve()
    fake_status: dict[Path, str] = {sample_path: "modified"}
    mock_get = Mock(return_value=fake_status)
    mock_compute = Mock(return_value=set())
    monkeypatch.setattr(explorer_tree_module, "get_status_map", mock_get)
    monkeypatch.setattr(explorer_tree_module, "compute_dirty_dirs", mock_compute)

    explorer_tree.refresh_git_status()

    mock_compute.assert_called_once_with(fake_status, root=tmp_path.resolve())


def test_refresh_git_status_assigns_dirty_dirs(
    explorer_tree: _ExplorerTree,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: compute_dirty_dirs の返り値が _dirty_dirs に反映される。
    fake_dirty = {(tmp_path / "sub").resolve()}
    monkeypatch.setattr(explorer_tree_module, "get_status_map", Mock(return_value={}))
    monkeypatch.setattr(
        explorer_tree_module, "compute_dirty_dirs", Mock(return_value=fake_dirty)
    )

    explorer_tree.refresh_git_status()

    assert explorer_tree._dirty_dirs == fake_dirty


def test_refresh_git_status_calls_self_refresh(
    explorer_tree: _ExplorerTree,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: 状態更新後に self.refresh() が呼ばれる (再描画トリガ)。
    monkeypatch.setattr(explorer_tree_module, "get_status_map", Mock(return_value={}))
    monkeypatch.setattr(
        explorer_tree_module, "compute_dirty_dirs", Mock(return_value=set())
    )

    explorer_tree.refresh_git_status()

    # refresh は fixture 内で Mock 化済み
    refresh_mock = _ExplorerTree.refresh  # type: ignore[attr-defined]
    assert isinstance(refresh_mock, Mock)
    refresh_mock.assert_called()


def test_refresh_git_status_non_git_does_not_raise(
    explorer_tree: _ExplorerTree,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 Intent: 非 git ディレクトリ (空辞書) でも例外が出ないことを保証する。
    monkeypatch.setattr(explorer_tree_module, "get_status_map", Mock(return_value={}))
    monkeypatch.setattr(
        explorer_tree_module, "compute_dirty_dirs", Mock(return_value=set())
    )

    explorer_tree.refresh_git_status()

    assert explorer_tree._status_map == {}
    assert explorer_tree._dirty_dirs == set()
