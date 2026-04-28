---
id: "001"
title: "ペイン状態機械ヘルパを実装"
status: done
priority: 1
dependencies: []
estimated_complexity: medium
---

# Task: ペイン状態機械ヘルパを実装

## Goal

`#git` / `#ai` の collapse 状態を 3 ステート（`git-collapsed` / `default` / `ai-collapsed`）
として捉え、上下方向に 1 ステップ遷移するヘルパ `step_pane_state` を追加する。
旧 `toggle_pane_collapse` を本ヘルパに置き換え、`update_collapse_button_labels` を
固定ラベル＋端で disabled の `update_arrow_button_state` に書き換える。

## Interfaces

```python
# src/aidd_fv/commands/tui_pane_state.py

PaneState = Literal["git-collapsed", "default", "ai-collapsed"]  # 🔵


def current_pane_state(app: TuiApp) -> PaneState:  # 🔵
    """`#git` / `#ai` の `.collapsed` クラスから現状態を派生。

    両方 collapsed の不正状態は ai 側を優先して default 扱い
    （`restore_pane_collapse_state` で矯正されるため通常は到達しない）。
    """


def step_pane_state(app: TuiApp, direction: Literal["up", "down"]) -> None:  # 🔵
    """3 ステート機械を 1 ステップ進める。

    遷移表:
      up:   ai-collapsed → default → git-collapsed (端なら no-op)
      down: git-collapsed → default → ai-collapsed (端なら no-op)

    内部実装は既存 `expand_pane` / `collapse_pane` を組み合わせる。
    遷移後は `update_arrow_button_state` と `schedule_save_pane_state` を呼ぶ。
    端 (no-op) の場合は save をスキップして無駄な debounce を避ける。
    """


def update_arrow_button_state(app: TuiApp) -> None:  # 🔵
    """`#pane-arrow-up` / `#pane-arrow-down` の表示と enabled を更新。

    - ラベル: 常に `▲` / `▼` 固定
    - disabled: 現状態が端のとき True
        - git-collapsed → up を disable
        - ai-collapsed → down を disable
        - default → 両方 enable
    """


# 削除: toggle_pane_collapse, update_collapse_button_labels
```

## Test Strategy

- [ ] `current_pane_state` が `.collapsed` クラスから 3 ステートを正しく派生する
      （default / git-collapsed / ai-collapsed の各ケース）
- [ ] `step_pane_state(app, "down")` の遷移: default → ai-collapsed
- [ ] `step_pane_state(app, "up")` の遷移: ai-collapsed → default → git-collapsed
- [ ] 対称性: `step("down") → step("up")` で default → ai-collapsed → default に戻る
- [ ] 対称性: `step("up") → step("down")` で default → git-collapsed → default に戻る
- [ ] 端の no-op: ai-collapsed で `step("down")` は状態変更なし
- [ ] 端の no-op: git-collapsed で `step("up")` は状態変更なし
- [ ] `update_arrow_button_state` が状態に応じて `disabled` を切り替える
      （default では両方 enable、ai-collapsed で down を disable、git-collapsed で up を disable）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui_pane_state.py`
  （`expand_pane` / `collapse_pane` / `_resolve_collapsed_flags` /
  `schedule_save_pane_state`）
- 旧 `toggle_pane_collapse` は call site が無くなるので削除（このタスク内で
  `tui_app.py` の参照を残したままにすると import エラーになるため、タスク 004 と
  同時に PR 化する）
- `current_pane_state` は `_resolve_collapsed_flags` の結果を使い回す
- `step_pane_state` 内では `expand_pane` / `collapse_pane` を呼んだ後に
  `update_arrow_button_state` と `schedule_save_pane_state` を呼ぶ
- 旧 `update_collapse_button_labels` は完全削除（残すと dead code）

## Files

- 変更: `src/aidd_fv/commands/tui_pane_state.py`
- テスト: `tests/test_pane_state_machine.py` (新規)
