---
id: "001"
title: "依存追加とプロジェクト下準備"
status: done
priority: 1
dependencies: []
estimated_complexity: low
---

# Task: 依存追加とプロジェクト下準備

## Goal

`textual` / `rich` / `hermes-agent` を `uv add` で依存に追加し、`commands/`・`commands/widgets/`・`services/` ディレクトリと空 `__init__.py` を作成して、後続タスクの土台を整える。

## Interfaces

このタスクではインターフェース定義はなく、ディレクトリ構造のみ整備する。

```
src/agent_tsumiki/
├── commands/
│   ├── __init__.py        # 🔵 空ファイル
│   └── widgets/
│       └── __init__.py    # 🔵 空ファイル
└── services/
    └── __init__.py        # 🔵 空ファイル
```

`pyproject.toml` の依存追加（`uv add` 経由・直接編集は CON-002 で禁止）:

- `textual>=0.80` 🔵
- `rich>=13` 🔵
- `hermes-agent` 🔵 — git 依存。`uv add 'hermes-agent @ git+https://github.com/NousResearch/hermes-agent.git'` で `[tool.uv.sources]` 経由のピン留めを `uv` に任せる

## Test Strategy

- [ ] `uv sync` がエラーなく完了する
- [ ] `uv run pytest` で既存のテスト（`test_cli.py` の hello スモーク）が緑のまま
- [ ] `pyproject.toml` の `dependencies` に `textual>=0.80`, `rich>=13`, `hermes-agent` が含まれる
- [ ] 新規ディレクトリ `src/agent_tsumiki/commands/`, `src/agent_tsumiki/commands/widgets/`, `src/agent_tsumiki/services/` が `__init__.py` 付きで存在する
- [ ] `uv run ruff check .` がパスする（既存ルール準拠）

## Implementation Notes

- 依存追加は **必ず** `uv add` を使う（CLAUDE.md / CON-002）。`pyproject.toml` を直接手編集しない。
- hermes-agent は git 依存のため `uv add 'hermes-agent @ git+https://github.com/NousResearch/hermes-agent.git'` で追加し、`[tool.uv.sources]` に URL が記録されることを確認する。
- 解決失敗時は PRD §8.1 の対策（`[tool.uv.sources]` で URL を明示）に従って手当てする。
- `__init__.py` は中身を空のまま置けば良い（後続タスクで必要に応じて re-export を追加）。

## Files

- 新規: `src/agent_tsumiki/commands/__init__.py`
- 新規: `src/agent_tsumiki/commands/widgets/__init__.py`
- 新規: `src/agent_tsumiki/services/__init__.py`
- 変更: `pyproject.toml`（`uv add` の自動更新）
- 変更: `uv.lock`（自動更新）

## 関連要件

- CON-002（依存は `uv add` 経由）
- CON-003（`pyproject.toml` `[project.scripts]` の維持）
- FR-303（`--show-hidden` 等が後続で動くための土台）
