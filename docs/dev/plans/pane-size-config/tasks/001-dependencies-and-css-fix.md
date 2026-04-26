---
id: "001"
title: "依存追加と既存 CSS バグの修正"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: 依存追加と既存 CSS バグの修正

## Goal

`pyyaml` を直接依存に追加し、`textual` を `>=8.2,<9` に pin する。同時に `tui_app.tcss` の壊れたセレクタ (`#tree-placeholder` / `#git-placeholder`) を実 ID (`#tree` / `#git`) に修正し、tree/git ペインの幅・高さ指定が正しく適用される状態にする。

## Interfaces

ファイル変更のみのため公開インターフェースなし。

`pyproject.toml`（変更後）:

```toml
dependencies = [
    "hermes-agent",
    "pyyaml>=6",          # 🔵 PRD §9.2 で確定
    "rich>=13",
    "textual>=8.2,<9",    # 🔵 PRD §9.3 で確定（>=0.80 から狭める）
    "typer>=0.12",
]
```

`tui_app.tcss`（修正後の関連セクション）:

```css
#tree {                   /* 🔵 元: #tree-placeholder（PRD FR-007） */
    border: solid $primary;
}

#git {                    /* 🔵 元: #git-placeholder（PRD FR-007） */
    height: 1fr;
    border: solid $primary;
}
```

> 注: `#tree` / `#right` の `width` は本タスクでは設定しない（005 で Python 側から動的に注入）。CSS では `border` のみ残す。

## Test Strategy

- [ ] `uv sync` 後に `pyyaml` が import 可能（`python -c "import yaml; print(yaml.__version__)"`)
- [ ] `pyproject.toml` の `textual` 制約が `>=8.2,<9` に変わっている
- [ ] 既存テスト一式 (`uv run pytest`) が引き続き green（regression 0 件）
- [ ] `uv run ruff check .` / `uv run ruff format --check .` が pass
- [ ] tcss の `#tree-placeholder` / `#git-placeholder` 文字列が grep でヒットしないこと
- [ ] tcss の `#tree` セレクタが `border: solid $primary;` のみを持ち、`width` プロパティを持たない（005 で動的注入するため）

## Implementation Notes

- 参照すべき既存コード:
  - `pyproject.toml` (line 11 `dependencies` 配列)
  - `src/agent_tsumiki/commands/tui_app.tcss` (line 3-6, 17-20)
- 実装のヒント:
  - 依存追加は `uv add pyyaml` を使い `pyproject.toml` の手編集を避ける（CLAUDE.md ルール）
  - textual の pin 変更は `uv add 'textual>=8.2,<9'` で上書き
  - CSS 修正は単純なセレクタ rename
- 注意事項:
  - `tui_app.py` の `compose` は既に `id="tree"` / `id="git"` を使っているため Python 側変更は不要
  - `#tree` の `width: 30` / `#right` の `width: 40` は **削除する**。残すと 005 で `styles.width` を上書きしても CSS が再適用される可能性がある（Textual の優先順位）。実際には inline styles が優先されるが、本機能では Python 側を一意の真実とするため CSS 側の固定値を排除する

## Files

- 変更: `pyproject.toml`
- 変更: `uv.lock`（`uv sync` で自動更新）
- 変更: `src/agent_tsumiki/commands/tui_app.tcss`
- テスト: 新規追加なし（既存 regression のみ）
