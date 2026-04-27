---
id: "004"
title: "WorktreeChanged Message と Select.Changed ハンドラを追加"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: WorktreeChanged Message と Select.Changed ハンドラを追加

## Goal

`GitInfoPanel` に `WorktreeChanged` Message と `on_select_changed` ハンドラを追加し、
worktree が切り替わったとき親 (`TuiApp`) へイベントを伝搬させる（PRD FR-03）。

## Interfaces

```python
# src/aidd_fv/commands/widgets/git_info_panel.py
class GitInfoPanel(Vertical):
    class WorktreeChanged(Message):    # 🔵 FR-03
        def __init__(self, new_path: Path, old_path: Path) -> None:
            super().__init__()
            self.new_path = new_path
            self.old_path = old_path

    def on_select_changed(self, event: Select.Changed) -> None:
        # 🔵 FR-03: 値が変わったときのみ Message を post。
        # event.select.id == "git-header-select" のみ対象。
        ...
```

`old_path` は `self._cwd` を採用（`refresh_status` で更新する worktree の cwd）。

## Test Strategy

`tests/test_git_info_panel_select.py` に追加。

- [ ] Select の値を別 worktree に変更すると `WorktreeChanged` が 1 回 post される
- [ ] Message の `new_path` / `old_path` がそれぞれ正しい Path
- [ ] 現在値と同じ値が選ばれた場合は Message が発火しない（`event.value == self._cwd` ガード）
- [ ] `with select.prevent(Select.Changed): select.value = ...` でロールバックしたとき Message が
      二重発火しない（Textual の prevent 仕様の確認）
- [ ] 親 (`Pilot.app`) のメッセージキューで Message が観測できる

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/git_info_panel.py:168-176` — `FileChosen` Message パターン
  - Textual `Select.Changed` イベント仕様
- 実装のヒント:
  - `Select.value` は `Select.BLANK` の可能性があるので `event.value is Select.BLANK` を弾く
  - `event.select.id` で `"git-header-select"` か判定（OptionList の選択と分離）
  - `old_path` は `self._cwd`、新値は `Path(str(event.value))`
- 注意事項: `prevent` のスコープ外で `set_options` してから `value=` 代入すると Changed が出るため、
  ロールバック時は呼び出し元 (TuiApp) で `prevent` ブロックを使う

## Files

- 新規:（無し）
- 変更: `src/aidd_fv/commands/widgets/git_info_panel.py`
- テスト: `tests/test_git_info_panel_select.py` (拡張)
