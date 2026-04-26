---
id: "004"
title: "Splitter widget とドラッグイベント処理を実装"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: Splitter widget とドラッグイベント処理を実装

## Goal

`commands/widgets/splitter.py` に 1 セル幅の縦線ウィジェット `Splitter` を実装する。マウスダウン→ドラッグ→アップでターゲットペインの `styles.width` をリアルタイム更新し、確定時に `Splitter.Resized` メッセージを post する。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/splitter.py
from __future__ import annotations
from collections.abc import Callable

from textual import events
from textual.message import Message
from textual.widgets import Static


class Splitter(Static):                                       # 🔵
    DEFAULT_CSS = """
    Splitter { width: 1; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """

    class Resized(Message):                                   # 🔵
        def __init__(self, target_id: str, new_width: int) -> None:
            super().__init__()
            self.target_id = target_id
            self.new_width = new_width

    def __init__(
        self,
        target_id: str,                                       # 🔵
        min_width: int,                                       # 🔵
        max_width_fn: Callable[[], int],                      # 🔵
        *,
        sign: int = +1,                                       # 🟡 +1: 左 Splitter (右ドラッグで target 拡大)
                                                              #     -1: 右 Splitter (右ドラッグで target 縮小)
        id: str | None = None,
    ) -> None:
        super().__init__("│", id=id)
        self._target_id = target_id
        self._min_width = min_width
        self._max_width_fn = max_width_fn
        self._sign = sign
        self._drag_origin_x: int | None = None
        self._target_start_w: int = 0

    def on_mouse_down(self, event: events.MouseDown) -> None: ...  # 🔵
    def on_mouse_move(self, event: events.MouseMove) -> None: ...  # 🔵
    def on_mouse_up(self, event: events.MouseUp) -> None: ...      # 🔵
```

> 🟡 `sign` 設計判断: 右 Splitter (view↔right) は target=`#right` のため、ドラッグの x 軸増加方向と right_w の増減関係が逆になる。`sign=-1` を渡すことで `delta * sign` の単一式で両方向に対応する。PRD §5.4 注釈に「sign パラメータ または 専用クラス分岐」と選択肢が示されており、簡素化のため `sign` 採用。

## Test Strategy

`tests/test_splitter_widget.py` を新規作成。`textual.app.App` のテスト用最小ハーネスと `Pilot` を使う。

- [ ] Splitter を 1 個 mount したアプリで `Pilot.click` 後 `pilot.app.screen.query_one(Splitter)` が取得でき、`size.width == 1`
- [ ] `on_mouse_down` 後 `_drag_origin_x` が `event.screen_x` で記録され、`_target_start_w` が target ペインの現在幅で記録される
- [ ] `on_mouse_move`（capture 済み）で target ペインの `styles.width` が `_target_start_w + delta * sign` の clamp 結果に更新される
- [ ] `on_mouse_move` で `min_width` を下回る試行は `min_width` にクランプされる
- [ ] `on_mouse_move` で `max_width_fn()` を超える試行は上限にクランプされる
- [ ] `on_mouse_move` で `Splitter.Resized` メッセージが `post_message` されている（Pilot で `pilot.app.message_queue` を監視 or テスト用 collector）
- [ ] `on_mouse_up` で `_drag_origin_x` が `None` に戻り、`release_mouse` が呼ばれる
- [ ] `sign=-1` 設定時、右ドラッグ (delta>0) で target ペイン幅が **減少**する
- [ ] `on_mouse_down` 未呼び出しの状態で `on_mouse_move` が呼ばれても何もしない（早期 return）

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/widgets/file_view_pane.py`（既存 widget パターン）
  - `src/agent_tsumiki/commands/widgets/ai_chat_panel.py`（`Message` サブクラス + `post_message` パターン）
  - PRD §5.4（擬似コード）
- 実装のヒント:
  - `target = self.app.query_one(f"#{self._target_id}")` で対象を取得。target は `Widget` 型
  - `target.styles.width = new_w` は Textual の inline style 設定
  - `self.capture_mouse()` / `self.release_mouse()` で他 widget へのイベント漏れを防ぐ
  - `event.screen_x` を採用（`event.x` は widget ローカル座標で capture 中は安定しない）
  - `max_width_fn` は呼び出し側 (TuiApp) が `lambda: self.size.width - MIN_VIEW_WIDTH - MIN_OPPOSITE_WIDTH` を渡す。Splitter 単体では端末サイズを知らない設計で結合度を下げる
- 注意事項:
  - Textual の Pilot テストは `asyncio_mode = "auto"` 設定済み（pyproject.toml）。`async def test_*` で書く
  - メッセージ post の検証は `app.run_test()` のコンテキスト内で `pilot.pause()` 後に `target.styles.width` を直接確認する方が確実

## Files

- 新規: `src/agent_tsumiki/commands/widgets/splitter.py`
- テスト: `tests/test_splitter_widget.py`
