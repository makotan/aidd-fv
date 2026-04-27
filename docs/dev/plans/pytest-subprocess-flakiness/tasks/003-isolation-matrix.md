---
id: "003"
title: "切り分けマトリクス計測（single / 6 合算 / 全件）"
status: done
priority: 2
dependencies: ["001"]
estimated_complexity: medium
---

# Task: 切り分けマトリクス計測（single / 6 合算 / 全件）

## Goal

SIGSEGV が**何のテスト累積で発火するか**を定量化する。single-file → 6 ファイル合算 → 全件 の 3 段階で実行し、累積閾値を見積もる。Phase B の仮説選定根拠を作る。

## Interfaces

```bash
# パターン 1: single-file (各影響ファイル単独)
uv run pytest tests/test_tui_app_git_panel.py
uv run pytest tests/test_tui_tree_git_color.py
# (6 本それぞれ)

# パターン 2: 6 ファイル合算
uv run pytest \
  tests/test_tui_app_git_panel.py \
  tests/test_tui_app_e2e.py \
  tests/test_tui_app_perf.py \
  tests/test_tui_app_tree_git_wiring.py \
  tests/test_tui_tree_git_color.py \
  tests/test_vscode_like_file_view_e2e.py

# パターン 3: 全件
uv run pytest
```

## Test Strategy

- [ ] パターン 1（6 ファイル × 1 回）: SIGSEGV が出ない／出る／出にくいの分布を記録
- [ ] パターン 2（6 ファイル合算 × 3 回）: 全部 pass か、SIGSEGV が再現するか測定
- [ ] パターン 3（全件 × 3 回）: 002 のベースラインと一致するか確認
- [ ] FD / mach port 累積を観察するため、`uv run pytest -s --tb=short` に加え `lsof -p $(pgrep -n pytest)` を別 shell で 5 秒間隔サンプリングし最大値をレポート（任意）
- [ ] 結果から「どのパターンで初めて SIGSEGV が出るか」を切り分けレポートにまとめる

## Implementation Notes

- 参照すべき既存コード: 002 のベースラインログ
- 実装のヒント: 結果は `reports/isolation-matrix-2026-04-2X.md` に表形式で残す。`pattern, runs, passed, failed, errors, sigsegv_seen` の列構成
- 注意事項: パターン 2 で SIGSEGV が出た場合 → 仮説 1/2 が濃厚。出なかった場合 → 仮説 3/4/5（テスト総数依存）が濃厚

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/isolation-matrix-2026-04-2X.md`
- 変更: なし
- テスト: なし（計測タスク）
