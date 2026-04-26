---
id: 001
name: update-pyproject
status: done
complexity: low
depends_on: []
affects:
  - pyproject.toml
---

# 001: pyproject.toml のプロジェクト名・CLIエントリ更新

## ゴール

`pyproject.toml` の `name`, `description`, `[project.scripts]` を `aidd-fv` に更新する。

## 変更内容

### pyproject.toml

| 行 | 旧 | 新 |
|----|----|----|
| `[project].name` | `"agent-tsumiki"` | `"aidd-fv"` |
| `[project].description` | `"agent-tsumiki CLI"` | `"aidd-fv CLI"` |
| `[project.scripts]` キー | `agent-tsumiki` | `aidd-fv` |
| `[project.scripts]` 値 | `"agent_tsumiki.cli:app"` | `"aidd_fv.cli:app"` |

### 他フィールド

- `version`, `dependencies`, `dependency-groups`, `[tool.ruff]`, `[tool.pytest.ini_options]`, `[tool.uv.sources]` は変更しない。
- `[build-system]` は hatchling のまま据え置き。hatchling は `name` フィールドからアンダースコア化したパッケージ（`aidd_fv`）を src/ 配下から自動検出する。

## テスト方針

- このタスク単体ではテストは追加しない（ファイル設定の編集のみ）
- 005-verify で `uv sync` 成功・`uv run aidd-fv --help` 実行可能・`uv run pytest` 全パスを確認する

## 信号機

- 🔵 全フィールド: ユーザー指示と Python パッケージ命名規則の必然
