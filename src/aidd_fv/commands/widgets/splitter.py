"""Splitter: 1-cell bar widget supporting drag-to-resize on X or Y axis.

🔵 Intent: マウスダウン→ドラッグ→アップ で対象ペインの軸方向サイズ
(`styles.width` or `styles.height`) をリアルタイム更新し、`Splitter.Resized`
メッセージを post する。`sign` パラメータで target 拡大/縮小方向を切り替え、
`axis` パラメータで X 軸 (縦線) / Y 軸 (横線) を切り替える。

🔵 Intent (Task 007): Container 派生にリファクタすることで、`with Splitter(...):`
構文で子ウィジェット (collapse Button 等) を配置できるようにする。Static 派生では
レンダリング文字列を保持できる代わりに子要素を持てないため、Y 軸 splitter 内に
折りたたみボタンを直接置けない制約があった。Container 派生に切り替え、軸方向の
バー描画は背景色 (DEFAULT_CSS の `background: $primary 30%`) に委ねる。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from textual import events
from textual.containers import Container
from textual.message import Message


class Splitter(Container):
    """🔵 Intent: 1 セル幅 (X 軸) もしくは 1 セル高 (Y 軸) のバー。

    ドラッグで隣接ペインの軸方向サイズを変更する。Container 派生のため
    `with Splitter(...): yield Button(...)` の構文で子要素を内包できる。
    """

    # 🔵 Intent: X 軸モード用 CSS。縦線として 1 セル幅、高さは親いっぱい。
    DEFAULT_CSS_X = """
    Splitter { width: 1; height: 1fr; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """

    # 🔵 Intent: Y 軸モード用 CSS。横線として 1 セル高、幅は親いっぱい。
    DEFAULT_CSS_Y = """
    Splitter { width: 1fr; height: 1; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """

    # 🔵 Intent: Textual の DEFAULT_CSS は X 軸を既定として持たせる。
    # Y 軸時は __init__ 内で self.styles を上書きする。
    DEFAULT_CSS = DEFAULT_CSS_X

    class Resized(Message):
        """🔵 Intent: ドラッグ中の軸方向サイズ確定値を伝える。

        `new_width` フィールドは axis="y" 時も「軸方向の新サイズ (= 高さ)」を
        表す。フィールド名は後方互換のため変更しない。
        """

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
        axis: Literal["x", "y"] = "x",
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: target_id は同一 App 内の `#<id>` で query 可能なペインを指す。
        # max_width_fn は端末サイズ依存の上限を遅延評価で取得するため lambda 想定。
        # axis="y" 時は内部状態の意味が「高さ方向」に切り替わるが、フィールド名は
        # axis に依存しない統一名 (_drag_origin / _target_start) で管理する。
        # 🔵 Container 派生のため位置引数 "│"/"─" は受け取らず id のみ渡す。バー
        # 自体は背景色で描画する (DEFAULT_CSS の `background: $primary 30%`)。
        super().__init__(id=id)
        self._target_id = target_id
        self._min_width = min_width
        self._max_width_fn = max_width_fn
        self._sign = sign
        self._axis: Literal["x", "y"] = axis
        self._drag_origin: int | None = None
        self._target_start: int = 0

        # 🟡 Intent: Y 軸モード時はインラインで width/height/layout を上書き。
        # DEFAULT_CSS は class スコープ単位なので、X/Y を同 App 内で混在させても
        # 個々のインスタンスに対して正しいサイズを与えるためインラインを使う。
        # 🔵 Y 軸 (横バー) は子 Button を横並びに置きたいので layout=horizontal。
        if axis == "y":
            self.styles.width = "1fr"
            self.styles.height = 1
            self.styles.layout = "horizontal"
        else:
            self.styles.width = 1
            self.styles.height = "1fr"

    # 🔵 Intent: マウスキャプチャを開始し、軸に応じてドラッグ起点と target 現在
    # サイズを退避する。axis="x" は X 座標 + width、axis="y" は Y 座標 + height。
    def on_mouse_down(self, event: events.MouseDown) -> None:
        self.capture_mouse()
        target = self.app.query_one(f"#{self._target_id}")
        if self._axis == "x":
            self._drag_origin = event.screen_x
            self._target_start = target.size.width
        else:
            self._drag_origin = event.screen_y
            self._target_start = target.size.height

    # 🔵 Intent: ドラッグ未開始 (origin=None) なら何もしない。delta * sign で両
    # 方向対応。clamp 後 inline style に反映し、Resized を post する。axis に
    # よって座標源 (screen_x/screen_y) と書き戻し先 (width/height) を切り替える。
    def on_mouse_move(self, event: events.MouseMove) -> None:
        if self._drag_origin is None:
            return
        if self._axis == "x":
            current = event.screen_x
        else:
            current = event.screen_y
        delta = current - self._drag_origin
        new_size = self._target_start + delta * self._sign
        clamped = max(self._min_width, min(self._max_width_fn(), new_size))
        target = self.app.query_one(f"#{self._target_id}")
        if self._axis == "x":
            target.styles.width = clamped
        else:
            target.styles.height = clamped
        self.post_message(Splitter.Resized(self._target_id, clamped))

    # 🔵 Intent: マウスキャプチャを解放し、ドラッグ状態をクリアする。
    def on_mouse_up(self, event: events.MouseUp) -> None:
        self.release_mouse()
        self._drag_origin = None
