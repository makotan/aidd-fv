"""TASK-006/008: TuiApp の worktree 切替適用ロジックを集約するヘルパーモジュール。

🔵 Intent: `tui_app.py` の行数肥大を抑え、worktree 切替の手順 (root 差し替え →
子ウィジェット set_cwd/clear → reactive リセット → focus 復帰) を 1 箇所に
凝集する。`TuiApp._apply_worktree_switch` は本関数への薄い委譲とする。

タスク008: WorktreeChanged 受信時の dirty 分岐 / 確認ダイアログ表示 / ロール
バック処理 (`handle_worktree_changed`, `rollback_select`) も同モジュールに集約。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from textual.widgets import Select

from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.worktree_switch_confirm import (
    WorktreeSwitchChoice,
    WorktreeSwitchConfirmDialog,
)

if TYPE_CHECKING:
    from aidd_fv.commands.tui_app import TuiApp


def apply_worktree_switch(app: TuiApp, new_path: Path) -> None:
    """🔵 PRD FR-05: 新 root で TUI 全体をリロードする。

    手順:
      1. app.root_path = new_path
      2. _ExplorerTree.set_root(new_path)
      3. FileViewPane.set_cwd(new_path) → clear()
      4. GitInfoPanel.set_cwd(new_path) → refresh_status()
      5. app.current_path = None
      6. _refresh_tree_git_status()
      7. _ExplorerTree.focus()

    前提: `new_path.exists()` のチェックは呼び側 (008) で済ませる。
    例外は外に漏らさず、未マウント widget は `_try_query` 経由で no-op。
    """
    # 🔵 root_path はインスタンス属性。compose 直後でも常に存在する。
    app.root_path = new_path
    # 🔵 子 widget は _try_query で防御的に取得し、未マウント時は静かにスキップ。
    tree = app._try_query(_ExplorerTree)
    if tree is not None:
        tree.set_root(new_path)
    pane = app._try_query(FileViewPane)
    if pane is not None:
        pane.set_cwd(new_path)
        pane.clear()
    panel = app._try_query(GitInfoPanel)
    if panel is not None:
        panel.set_cwd(new_path)
        # 🟡 タスク008: refresh_status 中の Select.set_options + value 再設定が
        # 二次的な Select.Changed → WorktreeChanged を post しないよう Select
        # 全体を prevent ブロックで包む (PRD §8.1 二重発火防止)。
        select = app._try_query_id("#git-header-select", Select)
        if select is not None:
            with select.prevent(Select.Changed):
                panel.refresh_status()
        else:
            panel.refresh_status()
    # 🔵 reactive を None に戻す。watch_current_path は new=None を早期 return
    # するため副作用なし (FileViewPane.clear で既に空表示済み)。
    app.current_path = None
    # 🔵 新 root に対し git status を再計算し tree の色付けを反映。
    app._refresh_tree_git_status()
    # 🔵 PRD: 切替後フォーカスを左 Tree に戻す。
    if tree is not None:
        tree.focus()
    # 🔵 PRD US-4: 切替後に閲覧履歴をクリア。新 root に存在しないファイルへの
    # 戻りジャンプを防ぐ。
    app.reset_history()


def rollback_select(app: TuiApp, old_path: Path) -> None:
    """🔵 PRD §8.1: Select.value を二重 Changed なしで old_path に戻す。

    - 非 git ディレクトリ等で Select に options が無い場合や value が登録されて
      いない場合 InvalidSelectValueError が飛ぶため、options を一時拡張して
      str(old_path) を必ず代入できるようにし、テスト容易性も担保する。
    - prevent ブロック内なので Select.Changed は post されない。
    """
    select = app._try_query_id("#git-header-select", Select)
    if select is None:
        return
    target = str(old_path)
    with select.prevent(Select.Changed):
        try:
            select.value = target
        except Exception:
            # 🟡 options 未登録なら現在の options に target を追加して再代入。
            existing = list(select._options)  # type: ignore[attr-defined]
            merged = [*existing, (target, target)]
            select.set_options(merged)
            select.value = target


def handle_worktree_changed(app: TuiApp, event: GitInfoPanel.WorktreeChanged) -> None:
    """🔵 PRD FR-04: GitInfoPanel.WorktreeChanged ハンドラ本体。

    - new_path.exists()==False → notify_error + Select ロールバック
    - dirty==False             → 即時 _apply_worktree_switch
    - dirty==True              → 確認ダイアログ → discard/save/cancel 分岐
    """
    new_path = event.new_path
    old_path = event.old_path
    if not new_path.exists():
        app._notify_error(f"worktree が存在しません: {new_path}")
        rollback_select(app, old_path)
        return
    pane = app._try_query(FileViewPane)
    if pane is None or not pane.dirty:
        app._apply_worktree_switch(new_path)
        return

    def _on_choice(choice: WorktreeSwitchChoice | None) -> None:
        # 🔵 None は ESC 等の Modal dismiss(None)。cancel と同等扱い。
        if choice == "discard":
            app._apply_worktree_switch(new_path)
        elif choice == "save":
            # 🟡 Saved Message を契機に _apply_worktree_switch する。
            app._pending_switch_path = new_path
            if (p := app._try_query(FileViewPane)) is not None:
                p.save()
        else:  # "cancel" or None
            rollback_select(app, old_path)

    app.push_screen(
        WorktreeSwitchConfirmDialog(current_path=app.current_path),
        _on_choice,
    )
