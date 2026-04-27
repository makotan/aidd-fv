---
id: "010"
title: "HelpScreen にヘッダ Select の説明を追加"
status: done
priority: 4
dependencies: []
estimated_complexity: low
---

# Task: HelpScreen にヘッダ Select の説明を追加

## Goal

PRD §11.2 の通り、HelpScreen に「ヘッダの Select で worktree 切替」の説明を追記する。

## Interfaces

新規 API は無し。`help_screen.py` のヘルプ本文文字列に 1 セクションを追加。

```python
# src/aidd_fv/commands/widgets/help_screen.py
# 既存ヘルプ本文に以下を追加（GitInfoPanel セクション内）
"""
- ヘッダのプルダウン: 現在の git worktree を選択して TUI の作業ルートを切替。
  未保存変更がある場合は破棄/キャンセル/保存して切替を確認。
"""
```

## Test Strategy

- [ ] HelpScreen を表示すると新しい説明文が含まれる（pilot で query 検証）
- [ ] 既存ヘルプ表示に regression が無い

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/help_screen.py` — ヘルプ本文の構造
  - `tests/test_help_screen.py`（既存があれば）
- 注意事項:
  - 文言は他セクションと同じトーン・記法に揃える
  - 本タスクは並列実行可能（他タスクをブロックしない）

## Files

- 新規:（無し）
- 変更: `src/aidd_fv/commands/widgets/help_screen.py`
- テスト: `tests/test_help_screen.py`（既存があれば拡張、無ければ新規は不要）
