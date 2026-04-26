---
id: "001"
title: "HelpScreen の骨組みと ? バインド連携"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: HelpScreen の骨組みと `?` バインド連携

## Goal

`HelpScreen(ModalScreen[None])` の最小骨組みを作り、`TuiApp` から `?` で開いて `esc` で閉じられる状態にする。中身は空 `TabbedContent` でよい（描画は 003 タスクで実装）。

## Interfaces

```python
# src/aidd_fv/commands/widgets/help_screen.py
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import TabbedContent, TabPane

PANE_IDS: tuple[str, ...] = ("tree", "view", "right")  # 🔵 既存3ペイン id と一致
HELP_KEY: str = "?"                                     # 🔵 PRD F-01（差し替え容易性のため定数化）


class HelpScreen(ModalScreen[None]):                    # 🔵 AICommandPalette と同パターン
    BINDINGS = [
        Binding("escape", "dismiss", "Close"),          # 🔵 PRD F-02
    ]

    def compose(self) -> ComposeResult:                 # 🔵 PRD §5.2
        with TabbedContent(id="help-tabs"):
            with TabPane("Shortcuts", id="help-tab-shortcuts"):
                yield VerticalScroll(id="help-shortcuts-body")
```

```python
# src/aidd_fv/commands/tui_app.py 差分
from aidd_fv.commands.widgets.help_screen import HelpScreen, HELP_KEY

BINDINGS = [
    ...,
    Binding(HELP_KEY, "show_help", "Help"),             # 🔵 PRD F-01
]

def action_show_help(self) -> None:                     # 🔵 既存 ai_palette と同じ呼び出し型
    self.push_screen(HelpScreen())
```

> 信号機: 全要素 🔵（既存 `AICommandPalette` と `TuiApp.action_ai_palette` のパターンに完全準拠）

## Test Strategy

`tests/test_help_screen.py` を新設し、`App.run_test()` パターンで以下を検証する。既存 `tests/test_ai_command_palette.py` を参考にする。

- [ ] **TC-01 相当**: `pilot.press("?")` 後、`app.screen_stack[-1]` が `HelpScreen` インスタンスである
- [ ] **TC-02 相当**: ヘルプを開いた状態で `pilot.press("escape")` 後、`app.screen_stack[-1]` が `HelpScreen` でない（元の screen に戻る）
- [ ] `HelpScreen.compose` の結果に `#help-tabs` (`TabbedContent`) と `#help-shortcuts-body` (`VerticalScroll`) が存在する
- [ ] エッジケース: ヘルプを2回連続で開閉してもクラッシュしない

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/ai_command_palette.py` — `ModalScreen` 派生のお手本（`BINDINGS` にタプル形式 `("escape", "dismiss", "Cancel")` を使っているが、本タスクでは `Binding("escape", "dismiss", "Close")` を使う点だけ注意）
  - `src/aidd_fv/commands/tui_app.py:66-74` — 既存 `BINDINGS` 末尾に追加
  - `src/aidd_fv/commands/tui_app.py:278` の `self.push_screen(AICommandPalette(), self._on_preset_selected)` — `push_screen` 呼び出し例。`HelpScreen` は戻り値不要なのでコールバック無し
- 実装のヒント:
  - `compose` 内では `with TabbedContent(...):` ブロックの中で `with TabPane(...):` を入れ子にし、`yield VerticalScroll(...)` で本体プレースホルダだけ用意する
  - `on_mount` はこのタスクでは **書かない**（003 で実装）。空状態で開閉できれば本タスクは完了
- 注意事項:
  - `BINDINGS` 追加が既存 `tests/test_tui_app_*` のスナップショット系を壊さないか軽くチェック（基本は新規追加なので影響しないはず）

## Files

- 新規: `src/aidd_fv/commands/widgets/help_screen.py`
- 変更: `src/aidd_fv/commands/tui_app.py` (`BINDINGS` に `?` 追加 + `action_show_help` + `HelpScreen` import)
- テスト: `tests/test_help_screen.py`
