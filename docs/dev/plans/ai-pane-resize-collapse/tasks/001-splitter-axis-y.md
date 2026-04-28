---
id: "001"
title: "Splitter に axis Y 軸対応を追加"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: Splitter に axis Y 軸対応を追加

## Goal

既存 `Splitter` クラスに `axis: Literal["x", "y"]` 引数を追加し、Y 軸時はマウス Y 差分で `target.styles.height` を更新できるようにする。X 軸の既存挙動には回帰しない。

## Interfaces

```python
from typing import Literal
from collections.abc import Callable

class Splitter(Static):
    DEFAULT_CSS_X = """
    Splitter { width: 1; height: 1fr; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """
    DEFAULT_CSS_Y = """
    Splitter { width: 1fr; height: 1; background: $primary 30%; }
    Splitter:hover { background: $primary 80%; }
    """

    class Resized(Message):
        # 🔵 既存メッセージを流用。new_width フィールドは axis Y 時も「軸方向の新サイズ」を表す
        def __init__(self, target_id: str, new_width: int) -> None: ...

    def __init__(
        self,
        target_id: str,
        min_width: int,
        max_width_fn: Callable[[], int],
        *,
        sign: int = +1,
        axis: Literal["x", "y"] = "x",   # 🔵 NEW
        id: str | None = None,
    ) -> None: ...

    def on_mouse_down(self, event: events.MouseDown) -> None:
        # 🔵 axis="x": _drag_origin_x = event.screen_x, _target_start_w = target.size.width
        # 🔵 axis="y": _drag_origin_y = event.screen_y, _target_start_h = target.size.height
        ...

    def on_mouse_move(self, event: events.MouseMove) -> None:
        # 🔵 axis="x": delta = event.screen_x - origin → target.styles.width = clamp(...)
        # 🔵 axis="y": delta = event.screen_y - origin → target.styles.height = clamp(...)
        ...
```

> 信号機: すべて 🔵（既存 X 軸ロジックに対称な拡張）

## Test Strategy

- [ ] `axis="x"` で X 軸の既存挙動 (target.styles.width 更新) が回帰なく動作する
- [ ] `axis="y"` で `event.screen_y` 差分が `target.styles.height` に反映される
- [ ] `axis="y"` で `min_width` / `max_width_fn` が高さの clamp 上下限として機能する
- [ ] `axis="y"` で `Splitter.Resized(target_id, new_width)` が clamp 後の高さで post される
- [ ] DEFAULT_CSS が axis に応じて `width: 1; height: 1fr` ↔ `width: 1fr; height: 1` に切り替わる
- [ ] エッジケース: ドラッグ未開始 (mouse_down 前) の mouse_move は no-op

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/splitter.py` (現 X 軸実装)
- 実装のヒント:
  - 内部状態 `_drag_origin: int | None` と `_target_start: int` を axis に依存しない命名に統一する案も検討
  - DEFAULT_CSS は class 変数のまま、`__init__` で `self.styles` を `width/height` 設定する動的アプローチでも可
  - `Resized` メッセージのフィールド名は `new_width` のままでよい（軸方向のサイズと解釈）
- 注意事項: 既存呼び出し (`splitter-left` / `splitter-right`) は `axis` を渡さずデフォルト `"x"` で動くこと

## Files

- 変更: `src/aidd_fv/commands/widgets/splitter.py`
- テスト: `tests/test_splitter_axis.py` (新規) または既存 `tests/test_splitter_widget.py` 拡張
