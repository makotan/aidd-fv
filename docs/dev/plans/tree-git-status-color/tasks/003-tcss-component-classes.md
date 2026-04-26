---
id: "003"
title: "tui_app.tcss に component class 色定義 7 個を追加"
status: done
priority: 2
dependencies: []
estimated_complexity: low
---

# Task: tui_app.tcss に component class 色定義 7 個を追加

## Goal

DirectoryTree の git ステータス用 component class を `tui_app.tcss` に宣言し、
Catppuccin Mocha 系のデフォルト色を割り当てる。Python 側にカラーコードを書かない
ためのスタイル基盤を整える (FR-04 / NFR-02)。

## Interfaces

```tcss
/* src/agent_tsumiki/commands/tui_app.tcss に追記 */

_ExplorerTree > .directory-tree--git-untracked { color: #A6E3A1; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-modified  { color: #F9E2AF; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-staged    { color: #89B4FA; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-deleted   { color: #F38BA8; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-renamed   { color: #CBA6F7; }   /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-conflict  { color: #EBA0AC; text-style: bold; }  /* 🔵 PRD §5.4 */
_ExplorerTree > .directory-tree--git-dir-dirty { color: #F9E2AF; }   /* 🔵 PRD §5.4 (modified と同色 / bold なし) */
```

> 信号機: 全エントリ 🔵 (PRD §5.4 表でデフォルト色まで明示)

## Test Strategy

このタスク自体に直接の単体テストは無い。視覚的検証はタスク 007 (pilot 統合テスト)
で行う。本タスク完了の判定は以下:

- [ ] `tui_app.tcss` に 7 個の宣言が存在する (`grep` で確認可能)
- [ ] 既存の `#tree`, `#view`, `Splitter`, `#git`, `#ai` 等の宣言は変更されていない
- [ ] `uv run agent-tsumiki tui` で起動して例外が出ない (CSS 構文エラー無し)
- [ ] 既存 TUI スモークテスト (`tests/test_tui_app_layout.py` 等) が緑のまま

## Implementation Notes

- 参照すべき既存コード:
  - `src/agent_tsumiki/commands/tui_app.tcss` の末尾 (現在は `#palette-box Button` まで)
- 実装のヒント:
  - 追記位置はファイル末尾で OK。コメントで `/* TASK: tree-git-status-color */`
    のようにブロックを区切ると後続レビューが楽。
  - Textual の component class セレクタ表記は `Widget > .class-name` 形式。
    親セレクタは Python クラス名 `_ExplorerTree` を使う。
- 注意事項:
  - **Python 側にカラーコードを書かない** (NFR-02)。
  - `directory-tree--git-conflict` のみ `text-style: bold` を付ける (PRD §5.4)。
  - `directory-tree--git-dir-dirty` は modified と同色だが bold は付けない。
  - 既存の `directory-tree--folder` 等の Textual 標準 component class とは独立した
    名前空間 (`directory-tree--git-*`) を使うため衝突リスクは無し (R7)。

## Files

- 新規: -
- 変更: `src/agent_tsumiki/commands/tui_app.tcss`
- テスト: -
