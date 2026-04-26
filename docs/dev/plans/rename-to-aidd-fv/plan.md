# Plan: rename-to-aidd-fv

## Requirements Summary

プロジェクト名を `agent-tsumiki` から `aidd-fv` にリネームする。

### スコープ

| 種別 | 旧 | 新 |
|------|----|----|
| PyPI / プロジェクト名 | `agent-tsumiki` | `aidd-fv` |
| Python パッケージ（ディレクトリ・import） | `agent_tsumiki` | `aidd_fv` |
| CLI コマンド名（`[project.scripts]`） | `agent-tsumiki` | `aidd-fv` |
| ユーザー設定ディレクトリ | `~/.config/agent-tsumiki/` | `~/.config/aidd-fv/` |

### 範囲外（やらないこと）

- 既存ユーザーの設定ファイル移行（個人・プロトタイプ規模のため）
- バージョン番号の bump（`0.1.0` のまま据え置き）
- リネームに伴うリポジトリ名・GitHub リモートの変更（必要なら別途）
- API ロジック・機能の変更

### 影響件数

- pyproject.toml: 2 箇所（`name`, `[project.scripts]` キー＋値）
- src/ 配下 Python 16 ファイル（import / 文字列）
- tests/ 配下 27 ファイル（import / 設定ディレクトリ文字列）
- ドキュメント 3 ファイル（README.md, CLAUDE.md, docs/dev/context.md）
- uv.lock（`uv sync` で再生成）

## Design Overview

### 命名ルール

- ハイフン区切り（`aidd-fv`）: PyPI 名・CLI コマンド・XDG 設定ディレクトリ
- アンダースコア区切り（`aidd_fv`）: Python パッケージ・モジュール import パス
  - Python の識別子はハイフンを含められないため、`agent_tsumiki` → `aidd_fv` への変換が必須

### リネーム戦略

1. **ディレクトリ名変更を git に追跡させる**: `git mv src/agent_tsumiki src/aidd_fv` を使い履歴を保つ
2. **import 一括置換**: `agent_tsumiki` → `aidd_fv` を src/ + tests/ で一括置換（`replace_all`）
3. **CLI / 設定ディレクトリ文字列の置換**: `"agent-tsumiki"` 文字列リテラル（hyphen 形式）を `"aidd-fv"` に個別置換
4. **検証**: `uv sync` で lock を再生成し、`uv run pytest` と `uv run ruff check .` を通す

### 信号機

- 🔵 リネーム自体（ユーザー明示指示）
- 🔵 Python パッケージのアンダースコア化（言語仕様上の必然）
- 🟡 設定ディレクトリ名の同時変更（プロジェクト名と整合させるのが自然 / 既存ユーザー設定の移行はスコープ外と判断）
- 🟡 バージョン据え置き（破壊的変更だが個人規模のため bump 不要と判断）

🔴 はなし。

## Task Dependency Graph

```
001-update-pyproject ─┐
                      ├─→ 005-verify
002-rename-package-and-imports ─→ 003-update-string-literals ─┤
                                                              │
004-update-docs ──────────────────────────────────────────────┘
```

- 001, 002, 004 は独立並列可
- 003 は 002 完了後（ディレクトリリネーム済み状態で文字列を編集）
- 005 は全タスク完了後の最終検証

## Cross-Plan Dependencies

なし。
