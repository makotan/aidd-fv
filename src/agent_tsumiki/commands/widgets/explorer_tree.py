"""DirectoryTree のサブクラス `_ExplorerTree` と git status 関連定数。

🔵 Intent: split-tui-app タスク 002 — `tui_app.py` に集中していた
DirectoryTree 拡張部分（dotfile フィルタ + git ステータス色分け）を
widgets パッケージへ切り出した。`tui_app.py` 側の旧定義はタスク 004 で
削除予定であり、本タスク完了時点では両方が共存する。
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from rich.style import Style
from rich.text import Text
from textual.widgets import DirectoryTree
from textual.widgets._directory_tree import DirEntry  # 🟡 Textual 内部 API
from textual.widgets._tree import TreeNode

from agent_tsumiki.services.git_info import (
    StatusCode,
    compute_dirty_dirs,
    get_status_map,
)

# 🔵 Intent: tree-git-status-color §5.3 / FR-05.
# StatusCode → component class 名のマッピング。
# 色 (HEX) は CSS 側 (tui_app.tcss) に閉じ込め、Python は class 名のみ参照する。
_GIT_STATUS_CLASS: dict[StatusCode, str] = {
    "untracked": "directory-tree--git-untracked",
    "modified": "directory-tree--git-modified",
    "staged": "directory-tree--git-staged",
    "deleted": "directory-tree--git-deleted",
    "renamed": "directory-tree--git-renamed",
    "conflict": "directory-tree--git-conflict",
}
# 🔵 ディレクトリ集約用の class 名 (compute_dirty_dirs ヒット時に適用)。
_GIT_DIR_DIRTY_CLASS: str = "directory-tree--git-dir-dirty"


class _ExplorerTree(DirectoryTree):
    """🔵 Intent: dotfile を `show_hidden` フラグで切り替えるための
    DirectoryTree サブクラス。`filter_paths` を override する。
    加えて Git 状態に応じた色分け (PRD §5.3 / FR-05) のため、
    `_status_map` / `_dirty_dirs` を保持し、`refresh_git_status()` で更新する。
    """

    COMPONENT_CLASSES: ClassVar[set[str]] = DirectoryTree.COMPONENT_CLASSES | {
        "directory-tree--git-untracked",
        "directory-tree--git-modified",
        "directory-tree--git-staged",
        "directory-tree--git-deleted",
        "directory-tree--git-renamed",
        "directory-tree--git-conflict",
        "directory-tree--git-dir-dirty",
    }

    def __init__(
        self,
        path: str,
        *,
        show_hidden: bool,
        id: str | None = None,
    ) -> None:
        super().__init__(path, id=id)
        self._show_hidden = show_hidden
        self._status_map: dict[Path, StatusCode] = {}
        self._dirty_dirs: set[Path] = set()

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        # 🔵 Intent: show_hidden=False のときは先頭が "." のエントリを除外する。
        if self._show_hidden:
            return list(paths)
        return [p for p in paths if not p.name.startswith(".")]

    def refresh_git_status(self) -> None:
        # 🔵 Intent: tree.path (= cwd) に対し get_status_map → compute_dirty_dirs
        # を順に呼び、内部キャッシュを更新したのち self.refresh() で再描画を促す。
        # 非 git リポジトリでは get_status_map が空辞書を返すので例外は発生しない。
        cwd = Path(self.path).resolve()
        self._status_map = get_status_map(cwd)
        self._dirty_dirs = compute_dirty_dirs(self._status_map, root=cwd)
        self.refresh()

    def render_label(
        self,
        node: TreeNode[DirEntry],
        base_style: Style,
        style: Style,
    ) -> Text:
        # 🔵 Intent: tree-git-status-color FR-05.
        # 親 DirectoryTree のラベル組み立て (アイコン+ファイル名+拡張子強調) を
        # そのまま尊重し、後段で git 状態に応じた component class の Style を
        # text 全域に重ね掛けする。色は CSS 側で定義され、ここでは class 名のみ参照。
        text = super().render_label(node, base_style, style)
        if node.data is None:
            return text
        path = Path(node.data.path).resolve()
        class_name: str | None = None
        # 🔵 ファイル/ディレクトリ判定: 実体を確認する (Path.is_dir)。
        # ディレクトリならば _dirty_dirs を、ファイルならば _status_map を引く。
        try:
            is_dir = path.is_dir()
        except OSError:
            is_dir = False
        if is_dir:
            if path in self._dirty_dirs:
                class_name = _GIT_DIR_DIRTY_CLASS
        else:
            code = self._status_map.get(path)
            if code is not None:
                class_name = _GIT_STATUS_CLASS[code]
        if class_name is not None:
            git_style = self.get_component_rich_style(class_name)
            text.stylize(git_style)
        return text
