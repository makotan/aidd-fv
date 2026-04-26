---
id: "005"
title: "全テスト・lint・format・CLI スモークの最終検証"
status: done
priority: 3
dependencies: ["004"]
estimated_complexity: low
---

# Task: 全テスト・lint・format・CLI スモークの最終検証

## Goal

分割後のリポジトリ全体が回帰なく動作することを確認し、Plan 完了とする。テスト・Lint・format・CLI スモークを全パスさせる。

## Interfaces

このタスクは検証のみで新しい API を追加しない。実行コマンド一覧:

```bash
# 全テスト
uv run pytest                               # 🔵

# Lint & Format
uv run ruff check .                         # 🔵
uv run ruff format --check .                # 🔵

# CLI スモーク (起動失敗していないことの確認)
uv run agent-tsumiki --help                 # 🔵
uv run agent-tsumiki tui --help             # 🔵
```

## Test Strategy

- [ ] `uv run pytest` が全件 PASS（既存 27 ファイルすべて）
- [ ] `uv run ruff check .` が exit 0
- [ ] `uv run ruff format --check .` が exit 0
- [ ] `uv run agent-tsumiki --help` がサブコマンド `tui` を含むヘルプを表示
- [ ] `uv run agent-tsumiki tui --help` がオプション一覧を表示
- [ ] 各分割後ファイルが 250 行以下である（`wc -l src/agent_tsumiki/commands/tui_app.py src/agent_tsumiki/commands/tui_default_services.py src/agent_tsumiki/commands/tui_ai_context.py src/agent_tsumiki/commands/widgets/explorer_tree.py`）
- [ ] `tui_app.py` から外部参照されている `TuiApp` と `_ExplorerTree` が引き続き import 可能（最低でも `python -c "from agent_tsumiki.commands.tui_app import TuiApp, _ExplorerTree"`）
- [ ] レポート `docs/dev/plans/split-tui-app/reports/verify-2026-04-26.md` を作成し、上記コマンドの結果と行数差分を記録

## Implementation Notes

- 参照すべき既存コード: `docs/dev/plans/ai-tui-explorer/reports/verify-2026-04-26.md`（レポート書式の参考）
- 実装のヒント:
  - 失敗があれば該当タスク (001-004) に戻って修正する。修正後は再度全コマンドを通す
  - 行数比較: 元 `tui_app.py` は 545 行 → 期待は 250 行以下。差分が大きい場合は分割の偏りを再点検
- 注意事項:
  - `pytest -m perf` 等の専用マーク付きテストがあれば、既存の運用に合わせる（既存 plan の reports を参照）
  - CLI スモークは TUI 本体起動 (`agent-tsumiki tui` を引数なし実行) は対話モードに入るため CI/手動検証では `--help` で代替する

## Files

- 新規: `docs/dev/plans/split-tui-app/reports/verify-2026-04-26.md`
- 変更: `docs/dev/plans/split-tui-app/tasks/00*.md` の各 frontmatter `status` を `done` へ
- テスト: なし
