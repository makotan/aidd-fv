"""Splitter: 1-cell vertical bar widget supporting drag-to-resize (TASK-004).

🔵 Intent: マウスダウン→ドラッグ→アップ で対象ペインの `styles.width` をリアル
タイムに更新し、`Splitter.Resized` メッセージを post する。`sign` パラメータで
左 Splitter (target 拡大方向) と右 Splitter (target 縮小方向) を切り替える。
"""

from __future__ import annotations

from collections.abc import Callable

from textual import events
from textual.message import Message
from textual.widgets import Static


class Splitter(Static):
    """🔵 Intent: 1 セル幅の縦線。ドラッグで隣接ペインの幅を変更する。"""

    DEFAULT_CSS = """
    Splitter { width: 1; height: 1fr; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """

    class Resized(Message):
        """🔵 Intent: ドラッグ中の幅確定値を伝える。TuiApp 側で debounce 保存に使う。"""

        def __init__(self, target_id: str, new_width: int) -> None:
            super().__init__()
            self.target_id = target_id
            self.new_width = new_width

    def __init__(
        self,
        target_id: str,
        min_width: int,
        max_width_fn: Callable[[], int],
        *,
        sign: int = +1,
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: target_id は同一 App 内の `#<id>` で query 可能なペインを指す。
        # max_width_fn は端末サイズ依存の上限を遅延評価で取得するため lambda 想定。
        super().__init__("│", id=id)
        self._target_id = target_id
        self._min_width = min_width
        self._max_width_fn = max_width_fn
        self._sign = sign
        self._drag_origin_x: int | None = None
        self._target_start_w: int = 0

    # 🔵 Intent: マウスキャプチャを開始し、ドラッグ起点 x と target 現在幅を記録。
    def on_mouse_down(self, event: events.MouseDown) -> None:
        self.capture_mouse()
        self._drag_origin_x = event.screen_x
        target = self.app.query_one(f"#{self._target_id}")
        self._target_start_w = target.size.width

    # 🔵 Intent: ドラッグ未開始 (origin=None) なら何もしない。delta * sign で両
    # 方向対応。clamp 後 inline style に反映し、Resized を post する。
    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._drag_origin_x is None:
            return
        delta = event.screen_x - self._drag_origin_x
        new_w = self._target_start_w + delta * self._sign
        clamped = max(self._min_width, min(self._max_width_fn(), new_w))
        target = self.app.query_one(f"#{self._target_id}")
        target.styles.width = clamped
        self.post_message(Splitter.Resized(self._target_id, clamped))

    # 🔵 Intent: マウスキャプチャを解放し、ドラッグ状態をクリアする。
    def on_mouse_up(self, event: events.MouseUp) -> None:
        self.release_mouse()
        self._drag_origin_x = None
