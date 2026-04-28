---
id: "005"
title: "状態機械の単体テストを書く"
status: pending
priority: 2
dependencies: ["001"]
estimated_complexity: low
---

# Task: 状態機械の単体テストを書く

## Goal

`step_pane_state` / `current_pane_state` / `update_arrow_button_state` の 3 関数に対する
単体テストを `tests/test_pane_state_machine.py` に書く。Pilot を使わず、最小限の
TuiApp フィクスチャ（または既存 `_app_pilot` 系の流用）でテストを完結させる。

## Test Strategy

- [ ] `current_pane_state`: `.collapsed` クラス組合せから 3 ステートを派生
- [ ] `step_pane_state("down")`: default → ai-collapsed の遷移と `.collapsed` 付与
- [ ] `step_pane_state("up")`: ai-collapsed → default で `.collapsed` 除去
- [ ] `step_pane_state("up")`: default → git-collapsed
- [ ] `step_pane_state("down")`: git-collapsed → default
- [ ] **対称性**: `step("down") → step("up")` で default → ai-collapsed → default
- [ ] **対称性**: `step("up") → step("down")` で default → git-collapsed → default
- [ ] **端の no-op**: ai-collapsed で `step("down")` は変化なし、save が呼ばれない
- [ ] **端の no-op**: git-collapsed で `step("up")` は変化なし、save が呼ばれない
- [ ] `update_arrow_button_state`: ボタンラベルが固定 `▲` / `▼`、disabled が
      状態に応じて切り替わる

## Implementation Notes

- 参照すべき既存テスト: `tests/test_pane_collapse_state.py`
  （`expand_pane`/`collapse_pane`/旧 `toggle_pane_collapse` の単体テスト）。本タスクでは
  3 ステート機械観点で書き直し、旧テストは削除または step_pane_state ベースに移植
- 端 no-op で save がスキップされていることは `_save_timer` が None のままであること
  または `_pending_config` が None のままであることで検証
- `git_height` 退避ロジック（`_last_git_height`）に副作用がないことも確認
  （ai-collapsed → default では `_last_git_height` を変更しない）

## Files

- 新規: `tests/test_pane_state_machine.py`
- 変更/削除: `tests/test_pane_collapse_state.py` （旧 `toggle_pane_collapse` テストを移植）
