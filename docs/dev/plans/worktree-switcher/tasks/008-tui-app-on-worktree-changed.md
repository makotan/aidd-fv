---
id: "008"
title: "TuiApp.on_git_info_panel_worktree_changed を実装"
status: done
priority: 2
dependencies: ["004", "006", "007"]
estimated_complexity: medium
---

# Task: TuiApp.on_git_info_panel_worktree_changed を実装

## Goal

`GitInfoPanel.WorktreeChanged` を受信し、dirty 状態に応じて即時切替 / 確認モーダル表示を分岐
させる（PRD FR-04）。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py
class TuiApp(App[None]):
    def on_git_info_panel_worktree_changed(            # 🔵 FR-04
        self, event: GitInfoPanel.WorktreeChanged
    ) -> None:
        """new_path.exists() を確認し、dirty を見て分岐。

        - new_path.exists() == False → notify_error + Select ロールバック
        - FileViewPane.dirty == False → _apply_worktree_switch(new_path)
        - dirty == True → push_screen(WorktreeSwitchConfirmDialog, callback)
            - "discard" → _apply_worktree_switch(new_path)
            - "save"    → FileViewPane.save() ; on_file_view_pane_saved 内で
                          条件付きで _apply_worktree_switch を呼ぶ仕組み
                          （pending_switch_path 属性で記憶）
            - "cancel"  → _rollback_select(event.old_path)
        """

    def _rollback_select(self, old_path: Path) -> None:    # 🔵 PRD §8.1
        """Select を二重発火なしで old_path にロールバック。
        with select.prevent(Select.Changed): select.value = str(old_path)
        """
```

`save → 切替` 連鎖の仕組み 🟡:
- `self._pending_switch_path: Path | None = None` を追加
- "save" 選択時: `self._pending_switch_path = new_path; FileViewPane.save()`
- 既存 `on_file_view_pane_saved` を拡張: `_pending_switch_path is not None` なら
  `_apply_worktree_switch(self._pending_switch_path)` してから clear
- save 失敗時 (Saved が来ない) は notify_error + ロールバック

## Test Strategy

`tests/test_tui_app_worktree_switch.py` を拡張（009 で詳細統合テストを書くので、ここでは
ハンドラ単体ロジックの確認に絞る）。

- [ ] dirty=False のとき即時 `_apply_worktree_switch` が呼ばれる
- [ ] dirty=True で "discard" を返すと `_apply_worktree_switch` が呼ばれる
- [ ] dirty=True で "cancel" を返すと Select 値が old_path にロールバックされ、
      切替前後で root_path が変わらない
- [ ] dirty=True で "save" を返すと `FileViewPane.save()` 後に `_apply_worktree_switch`
- [ ] new_path.exists() == False のとき notify_error + ロールバック
- [ ] "cancel" 後の Select.Changed が二重発火しない（`prevent` の効果）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:313-324` — `on_file_view_pane_saved` の現実装
  - `src/aidd_fv/commands/tui_app.py:367-373` — `push_screen + コールバック` パターン
- 実装のヒント:
  - `push_screen(Screen, callback)` のコールバック引数は `Optional[T]`（Esc で None になり得る）
    なので None を `cancel` 同等扱い
  - ロールバックの前に `_pending_switch_path = None` をリセット
- 注意事項:
  - save コールバック経由の二段階遷移は **タイマーや pilot 待機が必要** な統合テストになるため
    本タスクの単体テストでは monkeypatch でスキップし、009 の pilot 統合テストで本物を回す
  - PRD §8.1 のリスク「Select キャンセル時の二重 Changed」を確実に潰す

## Files

- 新規:（無し）
- 変更: `src/aidd_fv/commands/tui_app.py`
- 変更: `src/aidd_fv/commands/tui_worktree_switch.py` (handle_worktree_changed / rollback_select 追加)
- テスト: `tests/test_tui_app_worktree_switch.py` (006 で作成、本タスクで拡張)

IMPL_SUCCESS
