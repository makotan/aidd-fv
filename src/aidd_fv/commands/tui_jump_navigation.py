"""SearchResultPanel.Jump → ExplorerTree/FileViewPane ナビゲーション処理。

🔵 Intent: PRD F7 (auto-search-on-select task 010) — Jump メッセージを受けて
ExplorerTree の選択移動 + FileViewPane の View タブ表示 + 行カーソル移動を行う。
TuiApp 本体の肥大化を避けるため自由関数モジュールへ切り出す。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual.widgets import TabbedContent

from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel

if TYPE_CHECKING:
    from aidd_fv.commands.tui_app import TuiApp


def handle_jump(app: TuiApp, event: SearchResultPanel.Jump) -> None:
    """🔵 PRD F7: Jump メッセージのメインハンドラ。

    - path 不存在 / ディレクトリは log のみ残して return (例外を出さない)
    - ExplorerTree.reveal_path で左 Tree の選択を同期
    - FileViewPane.load_file + view タブ active 化
    - line is not None なら AnnotatedTextArea.cursor_location をクランプ後設定
    """
    path = event.path
    try:
        if not path.exists() or path.is_dir():
            app.log(f"Jump target missing or not a file: {path}")
            return
    except OSError as exc:
        app.log(f"Jump path stat failed: {exc}")
        return

    try:
        app.current_path = path
        if (tree := app._try_query(_ExplorerTree)) is not None:
            tree.reveal_path(path)
        if (pane := app._try_query(FileViewPane)) is not None:
            pane.load_file(path)
            try:
                tabs = pane.query_one("#tabs", TabbedContent)
                tabs.active = "view-tab"
            except Exception:
                pass
            if event.line is not None:
                move_cursor_to_line(pane, event.line)
    except Exception as exc:  # 🔵 UI を壊さない (best-effort)。
        app.log(f"Jump handling failed: {exc}")


def move_cursor_to_line(pane: FileViewPane, line: int) -> None:
    """🔵 AnnotatedTextArea.cursor_location = (row, 0) に設定。

    row は ``max(0, min(line - 1, last_row))`` でクランプし、ファイル末尾を
    超えても安全に収める。1-based の line を想定。
    """
    try:
        text_area = pane.query_one("#text-area", AnnotatedTextArea)
    except Exception:
        return
    try:
        line_count = text_area.document.line_count
    except Exception:
        line_count = 0
    last_row = max(0, line_count - 1)
    row = max(0, min(line - 1, last_row))
    try:
        text_area.cursor_location = (row, 0)
    except Exception:
        return
