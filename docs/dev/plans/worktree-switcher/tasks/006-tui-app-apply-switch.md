---
id: "006"
title: "TuiApp._apply_worktree_switch を実装"
status: done
priority: 2
dependencies: ["005"]
estimated_complexity: low
---

# Task: TuiApp._apply_worktree_switch を実装

## Goal

`TuiApp` に `_apply_worktree_switch(new_path)` を追加し、root 差し替え + 子ウィジェット
リロード + `current_path = None` を実行する（PRD FR-05）。

## Interfaces

```python
# src/aidd_fv/commands/tui_app.py
class TuiApp(App[None]):
    def _apply_worktree_switch(self, new_path: Path) -> None:    # 🔵 FR-05
        """新 root で TUI 全体をリロードする。

        手順:
          1. self.root_path = new_path
          2. _ExplorerTree.set_root(new_path)
          3. FileViewPane.set_cwd(new_path) → FileViewPane.clear()
          4. GitInfoPanel.set_cwd(new_path) → GitInfoPanel.refresh_status()
          5. self.current_path = None
          6. _refresh_tree_git_status()
          7. _ExplorerTree.focus()  （ルートにフォーカスを戻す）
        前提: new_path.exists() は呼び側 (_on_worktree_changed) でチェック済み。
        """
```

## Test Strategy

`tests/test_tui_app_worktree_switch.py` の前段として基本ケースを追加（009 の統合テスト前段）。

- [ ] `_apply_worktree_switch(new_path)` 後、`app.root_path == new_path`
- [ ] `_ExplorerTree.path == str(new_path)` に切り替わる
- [ ] `FileViewPane._cwd == new_path` かつ `_current_path is None`
- [ ] `GitInfoPanel._cwd == new_path` かつヘッダの Select 値が new_path に更新
- [ ] `app.current_path is None`
- [ ] Tree にフォーカスが戻る（`app.focused` が `_ExplorerTree`）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.py:308-324` — 既存 `action_refresh_git` /
    `on_git_info_panel_file_chosen` のパターン
  - `_try_query` ヘルパで widget 取得時の例外を吸収する慣習
- 実装のヒント:
  - 順序は「root 差し替え → 子 set_* → reactive 更新 → focus」が安全
  - `current_path = None` は `watch_current_path` 経由で副作用を起こさないため Path 型のガード OK
- 注意事項:
  - `new_path.exists()` のチェックは `on_git_info_panel_worktree_changed` (008) で行うため本関数では省略
  - 例外は外に漏らさない（Save 失敗等は呼び側で扱う）

## Files

- 新規:（無し）
- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_worktree_switch.py` (新規だが本タスクでは _apply_worktree_switch 単体ケースのみ)

IMPL_SUCCESS
