---
id: "007"
title: "WorktreeSwitchConfirmDialog ModalScreen を実装"
status: done
priority: 2
dependencies: []
estimated_complexity: medium
---

# Task: WorktreeSwitchConfirmDialog ModalScreen を実装

## Goal

dirty 状態で worktree 切替が要求されたとき表示する 3 択 ModalScreen を実装する（PRD FR-06）。

## Interfaces

```python
# src/aidd_fv/commands/widgets/worktree_switch_confirm.py (新規)
from typing import Literal
from pathlib import Path
from textual.screen import ModalScreen

WorktreeSwitchChoice = Literal["discard", "cancel", "save"]

class WorktreeSwitchConfirmDialog(ModalScreen[WorktreeSwitchChoice]):  # 🔵 FR-06
    """dirty 時の確認ダイアログ。

    BINDINGS:
      - d / Enter on [破棄]   → dismiss("discard")
      - escape / [キャンセル] → dismiss("cancel")
      - s / [保存して切替]    → dismiss("save")
    """

    BINDINGS = [
        ("d", "discard", "Discard"),     # 🟡 PRD §5.4.2 推奨キー
        ("escape", "cancel", "Cancel"),
        ("s", "save", "Save & Switch"),
    ]

    def __init__(self, *, current_path: Path | None) -> None:
        super().__init__()
        self._current_path = current_path

    def compose(self) -> ComposeResult: ...   # 🔵 PRD §5.4.2 のレイアウト
    def action_discard(self) -> None: self.dismiss("discard")
    def action_cancel(self) -> None: self.dismiss("cancel")
    def action_save(self) -> None: self.dismiss("save")
    def on_button_pressed(self, event: Button.Pressed) -> None: ...
```

UI 表示:
```
┌──── 未保存の変更 ────┐
│ <basename> に未保存の│
│ 変更があります       │
│ [破棄] [キャンセル]  │
│      [保存して切替]  │
└──────────────────────┘
```

## Test Strategy

`tests/test_worktree_switch_confirm.py` (新規) で pilot ベース。

- [ ] ファイル名と「未保存の変更があります」が表示される
- [ ] `d` キー押下で `dismiss("discard")` が発火
- [ ] `Esc` キー押下で `dismiss("cancel")` が発火
- [ ] `s` キー押下で `dismiss("save")` が発火
- [ ] 各ボタン (`#btn-discard`, `#btn-cancel`, `#btn-save`) クリックで対応する dismiss が発火
- [ ] `current_path is None` の場合でもクラッシュしない（"未保存の変更があります" のみ表示）

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/help_screen.py` — 既存の ModalScreen 実装パターン
  - `src/aidd_fv/commands/widgets/ai_command_palette.py` — dismiss コールバックパターン
- 実装のヒント:
  - `ModalScreen[WorktreeSwitchChoice]` のジェネリック引数は dismiss の引数型を表す
  - ボタン id は `btn-discard` / `btn-cancel` / `btn-save` で統一
  - レイアウトは `Vertical(Label, Horizontal(Button×3))` の素朴な構成で十分
- 注意事項:
  - tcss を別ファイルにせず `DEFAULT_CSS` で定義する選択肢もある（小さな Modal のため）
  - `BINDINGS` の `priority=True` は不要（モーダル内のみで有効）

## Files

- 新規:
  - `src/aidd_fv/commands/widgets/worktree_switch_confirm.py`
- 変更:（無し）
- テスト: `tests/test_worktree_switch_confirm.py` (新規)
