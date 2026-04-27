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

from aidd_fv.services.git_info import (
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
        self._root_resolved: Path = Path(path).resolve()

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        # 🔵 Intent: show_hidden=False のときは先頭が "." のエントリを除外する。
        if self._show_hidden:
            return list(paths)
        return [p for p in paths if not p.name.startswith(".")]

    def set_root(self, new_path: Path) -> None:
        # 🔵 Intent: PRD FR-07 — worktree 切替で tree の root を差し替える
        # 公開 API。private 属性 (`_status_map` / `_dirty_dirs` / `_root_resolved`)
        # を呼び側に晒さないため本メソッドで一括更新する。`reload()` 自体は
        # DirectoryTree の公開 API でルート再列挙を起動する。
        self.path = str(new_path)
        self._root_resolved = new_path.resolve()
        self._status_map = {}
        self._dirty_dirs = set()
        self.reload()

    def set_show_hidden(self, value: bool) -> None:
        # 🔵 Intent: 実行中の dotfile 表示切替。`filter_paths` は呼び出し毎に
        # `self._show_hidden` を参照するため、フラグ更新後 `reload()` で再列挙する。
        if self._show_hidden == value:
            return
        self._show_hidden = value
        self.reload()

    def refresh_git_status(self) -> None:
        # 🔵 Intent: tree.path (= cwd) に対し get_status_map → compute_dirty_dirs
        # を順に呼び、内部キャッシュを更新したのち self.refresh() で再描画を促す。
        # 非 git リポジトリでは get_status_map が空辞書を返すので例外は発生しない。
        cwd = Path(self.path).resolve()
        self._root_resolved = cwd
        self._status_map = get_status_map(cwd)
        self._dirty_dirs = compute_dirty_dirs(self._status_map, root=cwd)
        self.refresh()

    def _git_class_for(self, path: Path, *, is_dir: bool) -> str | None:
        # 🟡 Intent: render_label から呼ばれる git クラス解決ヘルパ。
        #   優先順位:
        #     1. _status_map 直接ヒット (ファイル/ディレクトリ問わず)。
        #        porcelain は `?? newdir/` のようにディレクトリ単位で報告する
        #        ことがあり、その場合 _status_map のキーがディレクトリになる。
        #     2. 未追跡ディレクトリ祖先の伝播。
        #        親方向に _status_map を辿り、code == "untracked" の祖先が
        #        あれば配下のノードを untracked 色で塗る (git が中身を列挙
        #        しないため、これが無いと配下が全て無色になる)。
        #     3. ディレクトリの集約色 (_dirty_dirs)。
        direct = self._status_map.get(path)
        if direct is not None:
            return _GIT_STATUS_CLASS[direct]
        # 親方向に untracked ディレクトリを探索 (tree root を上限とする)。
        for parent in path.parents:
            if parent == self._root_resolved:
                break
            ancestor_code = self._status_map.get(parent)
            if ancestor_code == "untracked":
                return _GIT_STATUS_CLASS["untracked"]
        if is_dir and path in self._dirty_dirs:
            return _GIT_DIR_DIRTY_CLASS
        return None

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
        try:
            is_dir = path.is_dir()
        except OSError:
            is_dir = False
        class_name = self._git_class_for(path, is_dir=is_dir)
        if class_name is not None:
            git_style = self.get_component_rich_style(class_name)
            text.stylize(git_style)
        return text

    def reveal_path(self, path: Path) -> None:
        """🟡 Intent: PRD §5.3.4 / FR-08。

        指定パスまで Tree を段階展開し、最終ノードを `select_node` する。
        ルート → 子方向に祖先を順に列挙し、各段階で `expand()` → 子の線形検索を
        行う best-effort 実装。途中でノードが見つからなければ静かに return する。

        DirectoryTree の子ノードロードはイベントループに乗って遅延されるため、
        各祖先について 1 ステップずつ進めて未ロード時は `call_after_refresh`
        で次のステップを再スケジュールする。最終的に target に到達したら
        `select_node` して終了。途中で見つからなければ静かに諦める。

        制約:
          - Textual 公開 API (`expand` / `select_node` / `TreeNode.children`
            / `call_after_refresh`) のみ使用。
          - 内部 `_paths_to_nodes` 等の private state には触らない。
        """
        try:
            target = path.resolve()
        except OSError:
            return
        try:
            rel = target.relative_to(self._root_resolved)
        except ValueError:
            return  # root 配下でないパス
        # parts が空（target == root）の場合はそのまま root を select する。
        if not rel.parts:
            try:
                self.select_node(self.root)
            except Exception:
                return
            return
        # 各祖先について最大 _REVEAL_MAX_RETRIES 回リトライしながら段階的に進む。
        self._reveal_step(self.root, self._root_resolved, list(rel.parts), 0)

    # 同一ステップでのリトライ上限 (best-effort・無限ループ防止)。
    _REVEAL_MAX_RETRIES: ClassVar[int] = 8

    def _reveal_step(
        self,
        node: TreeNode[DirEntry],
        cur: Path,
        remaining: list[str],
        retries: int,
    ) -> None:
        # 🟡 1 ステップだけ進めて未ロード子があれば次フレームに再スケジュール。
        if not remaining:
            try:
                self.select_node(node)
            except Exception:
                return
            return
        try:
            node.expand()
        except Exception:
            return
        next_part = remaining[0]
        next_path = cur / next_part
        child = self._find_child_node(node, next_path)
        if child is not None:
            # 既に子ノードが揃っているケース → 同フレームで継続。
            self._reveal_step(child, next_path, remaining[1:], 0)
            return
        if retries >= self._REVEAL_MAX_RETRIES:
            return  # 🟡 best-effort で諦める。
        # 🟡 子ノードがまだロードされていない可能性 → 次フレームに再試行。
        # `call_after_refresh` は通常のレンダリング後に呼ばれるため、
        # DirectoryTree の `_loader` worker による `_populate_node` が
        # その間に進む想定。
        try:
            self.call_after_refresh(
                self._reveal_step, node, cur, remaining, retries + 1
            )
        except Exception:
            return

    def _find_child_node(
        self, node: TreeNode[DirEntry], target: Path
    ) -> TreeNode[DirEntry] | None:
        # 🟡 Intent: reveal_path のヘルパ。`node.children` を線形検索し、
        # `child.data.path` を Path 化して target と比較する。
        for child in node.children:
            if child.data is None:
                continue
            try:
                child_path = Path(child.data.path).resolve()
            except OSError:
                continue
            if child_path == target:
                return child
        return None
