"""ファイル閲覧履歴ナビゲーション (back/forward) の TuiApp 委譲先モジュール。

🔵 PRD view-diff-history-nav §5.2/5.3: TuiApp に直接書くと 500 行を超えるため、
``tui_pane_state`` / ``tui_jump_navigation`` / ``tui_worktree_switch`` と同じ
委譲パターンで切り出す。

| 責務                              | 関数                          |
|-----------------------------------|-------------------------------|
| 旧 path を履歴に push             | push_old_path_to_history      |
| タブ切替時に back 末尾の mode 上書き | update_current_mode           |
| Back/Forward アクション            | history_back / history_forward |
| ボタン enabled 状態の同期         | refresh_history_buttons       |
| HistoryEntry 組み立て (内部)      | _snapshot_entry               |
| AnnotatedTextArea から行/モード取得 | _current_cursor_line / _current_view_mode |
| 過去スナップショットへ復元         | _navigate_to                  |
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from textual.widgets import TabbedContent

from aidd_fv.commands.tui_file_history import HistoryEntry, ViewMode
from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.file_view_pane import FileViewPane

if TYPE_CHECKING:
    from aidd_fv.commands.tui_app import TuiApp


# ---------------------------------------------------------------------------
# public API (TuiApp から委譲呼び出しされる)


def push_old_path_to_history(app: TuiApp, old: Path | None) -> None:
    """🔵 watch_current_path で旧 path を履歴に push する。

    - ``app._navigating`` が True (戻る/進む復元中) の場合は no-op
    - ``old`` が None の場合 (起動直後の初回設定) は no-op
    - ``old`` がディレクトリの場合 (porcelain 経由などで紛れ込むことがある) は no-op
    """
    if app._navigating:
        return
    if old is None:
        return
    entry = _snapshot_entry(app, old)
    if entry is None:
        return
    app._file_history.push(entry)


def update_current_mode(app: TuiApp, event: TabbedContent.TabActivated) -> None:
    """🔵 タブ切替時に back 末尾の mode を上書きする (新規エントリは作らない)。

    - ``app._navigating`` 中は復元由来の TabActivated なので no-op
    - ``current_path`` が None の場合は no-op
    - pane id が view-tab / diff-tab 以外 (将来の拡張タブ等) は no-op
    """
    if app._navigating:
        return
    if app.current_path is None:
        return
    pane = getattr(event, "pane", None)
    pane_id = getattr(pane, "id", None) if pane is not None else None
    if pane_id not in ("view-tab", "diff-tab"):
        return
    mode: ViewMode = "view" if pane_id == "view-tab" else "diff"
    cursor_line = _current_cursor_line(app)
    app._file_history.update_current(mode, cursor_line)


def history_back(app: TuiApp) -> None:
    """🔵 action_history_back の本体。"""
    if not app._file_history.can_go_back:
        return
    if app.current_path is None:
        return
    current = _snapshot_entry(app, app.current_path)
    if current is None:
        return
    target = app._file_history.go_back(current)
    if target is None:
        return
    _navigate_to(app, target)


def history_forward(app: TuiApp) -> None:
    """🔵 action_history_forward の本体。"""
    if not app._file_history.can_go_forward:
        return
    if app.current_path is None:
        return
    current = _snapshot_entry(app, app.current_path)
    if current is None:
        return
    target = app._file_history.go_forward(current)
    if target is None:
        return
    _navigate_to(app, target)


def refresh_history_buttons(app: TuiApp) -> None:
    """🔵 FileViewPane.set_history_buttons_enabled に can_go_back/forward を伝える。

    FileViewPane が未マウント (compose 直後等) なら no-op。
    """
    pane = app._try_query(FileViewPane)
    if pane is None:
        return
    pane.set_history_buttons_enabled(
        back=app._file_history.can_go_back,
        forward=app._file_history.can_go_forward,
    )


# ---------------------------------------------------------------------------
# internal helpers


def _snapshot_entry(app: TuiApp, path: Path) -> HistoryEntry | None:
    """🔵 現在のタブ/カーソルを含む HistoryEntry を組み立てる。

    - ``path`` がディレクトリ / stat 失敗 → None
    - FileViewPane が未マウント → None (履歴を残しても復元不可能なため)
    """
    try:
        if path.is_dir():
            return None
    except OSError:
        return None
    if app._try_query(FileViewPane) is None:
        return None
    return HistoryEntry(
        file_path=path,
        mode=_current_view_mode(app),
        cursor_line=_current_cursor_line(app),
    )


def _current_cursor_line(app: TuiApp) -> int:
    """🔵 AnnotatedTextArea.cursor_location[0] を取得。未マウントは 0。"""
    pane = app._try_query(FileViewPane)
    if pane is None:
        return 0
    try:
        text_area = pane.query_one("#text-area", AnnotatedTextArea)
    except Exception:
        return 0
    try:
        return int(text_area.cursor_location[0])
    except Exception:
        return 0


def _current_view_mode(app: TuiApp) -> ViewMode:
    """🔵 #tabs.active から view/diff を判別。未マウントや不明は "view"。"""
    pane = app._try_query(FileViewPane)
    if pane is None:
        return "view"
    try:
        tabs = pane.query_one("#tabs", TabbedContent)
    except Exception:
        return "view"
    active = getattr(tabs, "active", None)
    if active == "diff-tab":
        return "diff"
    return "view"


def _navigate_to(app: TuiApp, entry: HistoryEntry) -> None:
    """🔵 過去スナップショットへ復元する。

    - ``app._navigating=True`` で囲み、watch_current_path / TabActivated の
      二重 push / update_current を抑止する
    - 例外時にも try/finally で必ず ``_navigating=False`` に戻す
    - 復元順: ``current_path`` → タブ → カーソル → スクロール
    """
    app._navigating = True
    try:
        app.current_path = entry.file_path
        pane = app._try_query(FileViewPane)
        if pane is None:
            return
        # タブ切替 (entry.mode に従う)。
        try:
            tabs = pane.query_one("#tabs", TabbedContent)
            target_tab = "diff-tab" if entry.mode == "diff" else "view-tab"
            if getattr(tabs, "active", None) != target_tab:
                tabs.active = target_tab
        except Exception:
            pass
        # カーソル位置復元 (last_row でクランプ)。
        try:
            text_area = pane.query_one("#text-area", AnnotatedTextArea)
        except Exception:
            text_area = None
        if text_area is not None:
            try:
                line_count = text_area.document.line_count
            except Exception:
                line_count = 0
            last_row = max(0, line_count - 1)
            row = max(0, min(entry.cursor_line, last_row))
            try:
                text_area.cursor_location = (row, 0)
            except Exception:
                pass
            try:
                text_area.scroll_cursor_visible()
            except Exception:
                pass
    finally:
        app._navigating = False
        # 復元後にボタン enabled を反映 (can_go_back/forward が変化している)。
        refresh_history_buttons(app)
