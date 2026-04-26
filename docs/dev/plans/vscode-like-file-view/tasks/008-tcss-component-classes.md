---
id: "008"
title: "tui_app.tcss に text-area-- 系 component class を定義"
status: done
priority: 3
dependencies: []
estimated_complexity: low
---

# Task: tui_app.tcss に text-area-- 系 component class を定義

## Goal

`commands/tui_app.tcss` に `AnnotatedTextArea` の 3 つの component class
(`text-area--added-line` / `text-area--modified-line` / `text-area--deleted-line`)
のスタイル定義を追加する。色は VSCode 風の薄い背景＋アクセントカラー。

## Interfaces

```tcss
/* tui_app.tcss 末尾に追加 */

/* 🔵 PRD §5.4 - Git 変更行マーカー */
AnnotatedTextArea > .text-area--added-line    { background: $success 10%; }
AnnotatedTextArea > .text-area--modified-line { background: $accent 10%; }
AnnotatedTextArea > .text-area--deleted-line  { color: $error; }
```

> 信号機: 🔵 全要素 PRD §5.4 で明示

## Test Strategy

- [ ] `uv run pytest` 全体 pass (TUI 起動できる回帰確認)
- [ ] (手動) TUI 起動し、変更があるファイルを開いた際に added/modified/deleted の
      色味が PRD §5.4 と一致する (薄緑 / 薄青 / 赤 gutter)
- [ ] (手動) ダーク / ライトテーマ切替時に component class が両方で見やすい
      (`$success`, `$accent`, `$error` は textual の意味的カラーなので追従する想定)

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/tui_app.tcss` (既存スタイル)
  - `tree-git-status-color` plan の component class 定義パターン
    (`docs/dev/plans/tree-git-status-color/plan.md`)
- 実装のヒント:
  - textual の `$success` / `$accent` / `$error` は CSS 変数。10% 透明度で薄背景になる
  - セレクタは `AnnotatedTextArea > .text-area--xxx` (子セレクタ) が公式パターン
- 注意事項:
  - 既存の TextArea のスタイル (もしあれば) には影響しない (component class は
    クラスローカル)

## Files

- 新規: なし
- 変更: `src/aidd_fv/commands/tui_app.tcss`
- テスト: なし (CSS は手動視認 + 既存テスト pass で十分)
