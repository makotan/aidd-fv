"""WorktreeSwitchConfirmDialog: dirty 時の worktree 切替確認ダイアログ (PRD FR-06).

🔵 Intent: 編集中ファイルが dirty な状態で worktree 切替が要求された際、
ユーザに「破棄 / キャンセル / 保存して切替」の 3 択を提示する ModalScreen。
選択結果は `dismiss()` で `WorktreeSwitchChoice` として返り、
呼び出し側 (TuiApp) のコールバックで実際の切替・保存処理を行う。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label

# 🔵 FR-06: dismiss が返す 3 値。
WorktreeSwitchChoice = Literal["discard", "cancel", "save"]


class WorktreeSwitchConfirmDialog(ModalScreen[WorktreeSwitchChoice]):
    """🔵 dirty 時の確認ダイアログ ModalScreen (PRD FR-06)。

    BINDINGS:
      - d → dismiss("discard")
      - escape → dismiss("cancel")
      - s → dismiss("save")
    Buttons:
      - #btn-discard / #btn-cancel / #btn-save
    """

    BINDINGS = [
        ("d", "discard", "Discard"),
        ("escape", "cancel", "Cancel"),
        ("s", "save", "Save & Switch"),
    ]

    DEFAULT_CSS = """
    WorktreeSwitchConfirmDialog {
        align: center middle;
    }

    WorktreeSwitchConfirmDialog #confirm-box {
        width: auto;
        height: auto;
        min-width: 40;
        max-width: 80;
        padding: 1 2;
        border: round $primary;
        background: $surface;
    }

    WorktreeSwitchConfirmDialog #confirm-title {
        content-align: center middle;
        text-style: bold;
        margin-bottom: 1;
    }

    WorktreeSwitchConfirmDialog #confirm-message {
        margin-bottom: 1;
    }

    WorktreeSwitchConfirmDialog #confirm-buttons {
        width: auto;
        height: auto;
        align-horizontal: center;
    }

    WorktreeSwitchConfirmDialog #confirm-buttons Button {
        margin: 0 1;
    }
    """

    def __init__(self, *, current_path: Path | None) -> None:
        # 🔵 Intent: 表示用 basename を保持。None の場合はメッセージのみ表示。
        super().__init__()
        self._current_path = current_path

    def compose(self) -> ComposeResult:
        # 🔵 Intent: Vertical(タイトル, メッセージ, Horizontal(ボタン×3))
        with Vertical(id="confirm-box"):
            yield Label("未保存の変更", id="confirm-title")
            message = self._build_message()
            yield Label(message, id="confirm-message")
            with Horizontal(id="confirm-buttons"):
                yield Button("破棄", id="btn-discard", variant="error")
                yield Button("キャンセル", id="btn-cancel")
                yield Button("保存して切替", id="btn-save", variant="primary")

    def _build_message(self) -> str:
        # 🔵 Intent: current_path があれば basename を含むメッセージ、
        # なければ汎用メッセージ。
        if self._current_path is not None:
            return f"{self._current_path.name} に未保存の変更があります"
        return "未保存の変更があります"

    def action_discard(self) -> None:
        self.dismiss("discard")

    def action_cancel(self) -> None:
        self.dismiss("cancel")

    def action_save(self) -> None:
        self.dismiss("save")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        # 🔵 Intent: ボタン id → choice の単純マッピング。
        mapping: dict[str, WorktreeSwitchChoice] = {
            "btn-discard": "discard",
            "btn-cancel": "cancel",
            "btn-save": "save",
        }
        choice = mapping.get(event.button.id or "")
        if choice is not None:
            self.dismiss(choice)
