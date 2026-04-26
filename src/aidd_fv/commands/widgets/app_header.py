"""AppHeader: Header subclass with a right-edge toggle Button (TASK-002).

🔵 Intent: 標準 Header の右端にトグル用 Button (`#toggle-right`) をドックし、
右ペイン表示/非表示の切り替え UI を提供する。クリック時は通常の
`Button.Pressed` イベントが App に伝搬する。
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Button, Header


class AppHeader(Header):
    """🔵 Intent: タスク指定の Header サブクラス。右端トグルボタン配置。"""

    DEFAULT_CSS = """
    AppHeader Button#toggle-right {
        dock: right;
        width: 3;
        min-width: 3;
        background: $primary 30%;
        border: none;
        padding: 0;
    }
    AppHeader Button#toggle-right:hover {
        background: $primary 80%;
    }
    """

    # 🔵 Intent: super().compose() で Header 標準パーツを yield した後、右端
    # ドックの Button を 1 つ追加する。Textual のバージョン差異で
    # super().compose() が空ジェネレータでも動くよう yield from を採用。
    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Button("▶", id="toggle-right")
