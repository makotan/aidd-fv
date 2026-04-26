---
id: "002"
title: "AppHeader ウィジェット新設と layout 差し替え"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: AppHeader ウィジェット新設と layout 差し替え

## Goal

`Header` を継承した `AppHeader` ウィジェットを新規作成し、右端にトグル `Button#toggle-right`（▶/◀）を配置する。`tui_layout.py` の `Header()` を `AppHeader()` に置換する。

## Interfaces

```python
# src/aidd_fv/commands/widgets/app_header.py (新規) 🔵
from textual.app import ComposeResult
from textual.widgets import Button, Header


class AppHeader(Header):
    """🔵 Header 右端にトグル Button を持つサブクラス。"""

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

    def compose(self) -> ComposeResult:  # 🟡 super().compose() の拡張は Textual 内部 API
        yield from super().compose()
        yield Button("▶", id="toggle-right")
```

## Test Strategy

`tests/test_app_header.py` (新規):

- [ ] `AppHeader` を `App` に mount すると、`#toggle-right` の Button が 1 つ存在する
- [ ] Button の初期ラベルが `"▶"`
- [ ] Pilot で Button を click したとき、`Button.Pressed` イベントが App に届く（`event.button.id == "toggle-right"`）
- [ ] フォールバック検証: `super().compose()` が壊れた場合に Button が描画されない場合のリスクメモ（テストではなく PR コメントとして）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/splitter.py` — widget 単独テストの作り方、`DEFAULT_CSS` 記法
  - `src/aidd_fv/commands/tui_layout.py` の `yield Header()` 箇所
  - `src/aidd_fv/commands/tui_app.tcss` — 既存スタイル記法
- 実装のヒント:
  - `Header.compose` は内部で `HeaderIcon` / `HeaderTitle` / `HeaderClock` を yield する。`super().compose()` 後に追加 widget を yield + `dock: right` で右端に配置
  - スタイルは widget の `DEFAULT_CSS` に集約（`tui_app.tcss` 側の追記は最小限）
  - `tui_layout.py` の import を `from .widgets.app_header import AppHeader` へ
- 注意事項:
  - Textual のバージョン違いで `super().compose()` の挙動が変わる可能性 → 動作確認時に Button が描画されない場合は PRD §8.1 のフォールバック（独自 Horizontal ヘッダー）に切替
  - 既存 `Header()` の機能（時計表示等）が失われていないことを目視確認

## Files

- 新規: `src/aidd_fv/commands/widgets/app_header.py`
- 変更: `src/aidd_fv/commands/tui_layout.py`
- 変更（任意・最小限）: `src/aidd_fv/commands/tui_app.tcss`
- テスト: `tests/test_app_header.py`
