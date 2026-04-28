"""Plan tui-full-reload: `Ctrl+R` 全体リロードロジックの委譲モジュール。

🔵 Intent: PRD §6.1 タスク 2 — `_ExplorerTree` の現在展開ノードを列挙する
純粋ヘルパ `collect_expanded_paths` を提供する。Task 003 で `apply_full_reload`
が同モジュールに追加され、reload 前のスナップショット → reload 後の
`reveal_path` 再展開ループにこのヘルパが消費される。

委譲モジュールの命名/構造は既存 `tui_worktree_switch.py` の前例に揃える。
"""

from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from aidd_fv.commands.tui_app import TuiApp
    from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree


def collect_expanded_paths(tree: _ExplorerTree | None) -> list[Path]:
    """ツリーで現在展開中のノードのパス一覧を返す。

    🔵 Intent: Plan tui-full-reload Task 002 で指定された純粋関数。
    Task 003 で reload 前のスナップショットとして使用され、reload 後に
    `reveal_path` を上から順に適用するための入力になる。

    挙動:
      - ルート自体は結果に含めない (reveal_path の対象は子孫のみ)
      - 再帰的にサブツリーを巡回し、`is_expanded == True` のノードの
        `data.path` を `Path` として収集する
      - `data` が None / `data.path` が None / 不正な値の場合は黙ってスキップ
      - 親ノードが子ノードより先にリストへ追加される DFS 走査により
        「親 → 子」の順序不変条件を保証する
      - `tree` が None の場合は空リストを返す

    引数:
        tree: `_ExplorerTree` インスタンス、または None。

    戻り値:
        展開中ノードの絶対 `Path` を親 → 子の順で並べたリスト。
    """
    if tree is None:
        return []

    result: list[Path] = []
    root = getattr(tree, "root", None)
    if root is None:
        return result

    # 🔵 ルートノードは結果から除外しつつ、その子から DFS で走査する。
    # ルートが折り畳まれているケースでは子もまだ可視化されないが、
    # 防御的に root.is_expanded をチェックせず children をそのまま辿る。
    for child in getattr(root, "children", []):
        _walk(child, result)
    return result


def _walk(node: Any, acc: list[Path]) -> None:
    """🔵 DFS で展開中ノードを `acc` に追加するヘルパ。

    `node` が展開されていない場合でも、親が展開→子が展開という Textual の
    Tree モデル上、子ノードが展開されているケースは原則発生しない。
    そのため未展開ノードに到達した時点で再帰を打ち切る (best-effort)。
    """
    if not getattr(node, "is_expanded", False):
        return
    path = _extract_path(node)
    if path is not None:
        acc.append(path)
    for child in getattr(node, "children", []):
        _walk(child, acc)


def _extract_path(node: Any) -> Path | None:
    """🔵 `node.data.path` を `Path` として安全に取り出す。

    - `data` が None なら None。
    - `data.path` が None / 空文字 / Path 化不能なら None。
    - 取得できれば絶対パス化を試み、失敗時は素の Path を返す。
    """
    data = getattr(node, "data", None)
    if data is None:
        return None
    raw = getattr(data, "path", None)
    if raw is None:
        return None
    try:
        candidate = Path(raw)
    except (TypeError, ValueError):
        return None
    try:
        return candidate.resolve()
    except OSError:
        return candidate


def _try_expand_path(tree: Any, target: Path) -> None:
    """🔵 reveal_path 後に target ノード自身を expand する best-effort ヘルパ。

    `_ExplorerTree.reveal_path` は target を `select_node` するだけで expand
    しないため、reload 後の展開保持テスト (PRD §7.2 シナリオ4) ではここで
    補完する。target に対応するノードを root から DFS で探し、見つかれば
    `expand()` を呼ぶ。見つからない / 例外 → 静かに諦める (best-effort)。
    """
    root = getattr(tree, "root", None)
    if root is None:
        return
    try:
        target_resolved = target.resolve()
    except OSError:
        target_resolved = target

    def _find(node: Any) -> Any:
        for child in getattr(node, "children", []):
            data = getattr(child, "data", None)
            if data is not None:
                raw = getattr(data, "path", None)
                if raw is not None:
                    try:
                        candidate = Path(raw).resolve()
                    except OSError:
                        candidate = Path(raw)
                    if candidate == target_resolved:
                        return child
            found = _find(child)
            if found is not None:
                return found
        return None

    with contextlib.suppress(Exception):
        node = _find(root)
        if node is not None:
            with contextlib.suppress(Exception):
                node.expand()


def apply_full_reload(app: TuiApp) -> None:
    """🔵 Intent: PRD §5.3 / Plan tui-full-reload Task 003 の 5 ステップ構成。

    Ctrl+R 全体リロードのオーケストレーション。

    実行順:
      1. FileViewPane.reload()              (sync)
      2. expanded = collect_expanded_paths(tree)  (sync, スナップショット)
      3. app.run_worker(_restore(...), exclusive=False)
            - await tree.reload()
            - reveal_path(p) for p in expanded   (例外サイレント)
            - reveal_path(app.current_path)      (例外サイレント)
            - tree.refresh_git_status()
      4. GitInfoPanel.refresh_status()      (sync)
      5. SearchResultPanel.clear()          (sync)

    各 widget の取得は app._try_query() で None セーフに行う。widget が
    見つからない (mount 前 / トグルで非表示) 場合は当該ステップをスキップ。
    """
    # 遅延 import (循環回避): widget 型は実行時に解決する。
    from textual.widgets import Select

    from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
    from aidd_fv.commands.widgets.file_view_pane import FileViewPane
    from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
    from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel

    # Step 1: FileViewPane.reload (sync)
    pane = app._try_query(FileViewPane)
    if pane is not None:
        pane.reload()

    # Step 2: expanded スナップショット (list コピーで参照非共有を保証)。
    tree = app._try_query(_ExplorerTree)
    expanded: list[Path] = list(collect_expanded_paths(tree))

    # Step 3: 非同期 worker。tree が無ければスキップ。
    if tree is not None:
        # current_path は実行時参照ではなくスナップショットを worker に渡す。
        # (worker 起動以降に current_path が変わっても影響しないようにする)
        snapshot_current = getattr(app, "current_path", None)

        async def _restore() -> None:
            # 🟡 DirectoryTree.reload() は AwaitComplete を返すので await 可能。
            with contextlib.suppress(Exception):
                await tree.reload()
            # 🔵 reload 直後はルートの子ロードが非同期 worker で進む。
            # まずは root.expand() を呼び、複数フレーム yield して子を揃える。
            with contextlib.suppress(Exception):
                tree.root.expand()
            for _ in range(8):
                await asyncio.sleep(0)
            for p in expanded:
                with contextlib.suppress(Exception):
                    tree.reveal_path(p)
                # 🔵 reveal_path は call_after_refresh で複数フレームに渡って
                # ノードを段階展開する。worker 内でイベントループに何度か yield
                # して未ロード子の展開を消化させてから target 自身を expand する。
                for _ in range(8):
                    await asyncio.sleep(0)
                # 🔵 reveal_path は target を select_node するだけで expand しない。
                # 展開保持 (best-effort) のため、対応ノードを探して expand を試みる。
                _try_expand_path(tree, p)
                for _ in range(4):
                    await asyncio.sleep(0)
            if snapshot_current is not None:
                with contextlib.suppress(Exception):
                    tree.reveal_path(snapshot_current)
            with contextlib.suppress(Exception):
                tree.refresh_git_status()
            # 🔵 refresh_git_status / 内部 loader が走った後にもう一度 expand を
            # 呼び直して collapse 揺り戻しを抑える。複数フレーム yield して
            # DirectoryTree._loader を消化してから最終 expand する。
            for _ in range(20):
                await asyncio.sleep(0)
            for p in expanded:
                _try_expand_path(tree, p)
            # さらに後段: 別の loader が再度 collapse する場合に備えて
            # 数フレーム待ってもう一度 expand を試みる。
            for _ in range(10):
                await asyncio.sleep(0)
            for p in expanded:
                _try_expand_path(tree, p)

        app.run_worker(_restore(), exclusive=False)

    # Step 4: GitInfoPanel.refresh_status (sync, worker 外)
    # 🟡 refresh_status 中の set_options + value 再設定が Select.Changed →
    #    WorktreeChanged を post すると、handle_worktree_changed 側で path
    #    存在チェックに引っ掛かり AI ペインに不要なエラーが出る。
    #    apply_worktree_switch と同じく Select 全体を prevent ブロックで包む。
    panel = app._try_query(GitInfoPanel)
    if panel is not None:
        with contextlib.suppress(Exception):
            select = app._try_query_id("#git-header-select", Select)
            if select is not None:
                with select.prevent(Select.Changed):
                    panel.refresh_status()
            else:
                panel.refresh_status()

    # Step 5: SearchResultPanel.clear (sync)
    search = app._try_query(SearchResultPanel)
    if search is not None:
        with contextlib.suppress(Exception):
            search.clear()
