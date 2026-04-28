---
id: "004"
title: "TuiApp のボタン分岐と F9/F10 アクションを更新"
status: done
priority: 1
dependencies: ["001", "002"]
estimated_complexity: low
---

# Task: TuiApp のボタン分岐と F9/F10 アクションを更新

## Goal

`tui_app.py` の `on_button_pressed` と F9/F10 アクションを 3 ステート機械に対応させる。
旧 `action_toggle_git_collapse` / `action_toggle_ai_collapse` を
`action_pane_arrow_up` / `action_pane_arrow_down` にリネームし、`step_pane_state` を呼ぶ。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py

from aidd_fv.commands.tui_pane_state import step_pane_state

# BINDINGS: F9 / F10 のアクション名を更新
BINDINGS = [
    ...,
    Binding("f9", "pane_arrow_up", "Pane ▲", show=False),
    Binding("f10", "pane_arrow_down", "Pane ▼", show=False),
]


def on_button_pressed(self, event: Button.Pressed) -> None:
    bid = event.button.id
    if bid == "toggle-right":
        event.stop()
        self.action_toggle_right_pane()
    elif bid == "pane-arrow-up":
        event.stop()
        step_pane_state(self, "up")
    elif bid == "pane-arrow-down":
        event.stop()
        step_pane_state(self, "down")
    elif bid == "history-back":
        self.action_history_back()
    elif bid == "history-forward":
        self.action_history_forward()


def action_pane_arrow_up(self) -> None:  # 🔵
    step_pane_state(self, "up")


def action_pane_arrow_down(self) -> None:  # 🔵
    step_pane_state(self, "down")


# 削除: action_toggle_git_collapse, action_toggle_ai_collapse,
#       toggle_pane_collapse import
```

`restore_pane_collapse_state` の末尾は `update_collapse_button_labels` から
`update_arrow_button_state` 呼び出しに差し替える（タスク 001 のリネームに連動）。

## Test Strategy

- [ ] F9 押下で `action_pane_arrow_up` が呼ばれ状態が 1 段「上」に進む
- [ ] F10 押下で `action_pane_arrow_down` が呼ばれ状態が 1 段「下」に進む
- [ ] `#pane-arrow-up` クリックで `action_pane_arrow_up` 相当の遷移
- [ ] `#pane-arrow-down` クリックで `action_pane_arrow_down` 相当の遷移
- [ ] 起動時 `restore_pane_collapse_state` 後に矢印ボタンの disabled が現状態と一致

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui_app.py:445-469`,
  BINDINGS 定義箇所
- `action_*` のリネームは Textual の Binding action 名と一致させる必要があるため、
  `BINDINGS` の文字列も忘れずに更新する
- `tests/test_pane_collapse_actions.py` のような既存テストは新アクション名へ更新
- import の `toggle_pane_collapse` を削除し、`step_pane_state` を追加

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- 変更: `tests/test_pane_collapse_actions.py` （アクション名更新、または新規ファイルへ移行）
