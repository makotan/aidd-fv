---
id: "004"
title: "POC: OBJC_DISABLE_INITIALIZE_FORK_SAFETY での再現抑制検証"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: low
---

# Task: POC: OBJC_DISABLE_INITIALIZE_FORK_SAFETY での再現抑制検証

## Goal

仮説 1（macOS fork-after-thread）の検証として、環境変数 `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` でフルランの SIGSEGV が抑制されるかを確認する。短期 POC で本採用は別タスク。

## Interfaces

```bash
# POC 一発確認（恒久 conftest 変更はまだ行わない）
OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES uv run pytest 2>&1 \
  | tee docs/dev/plans/pytest-subprocess-flakiness/reports/poc-objc-2026-04-2X.log
```

> 🔵 環境変数のみ。コード変更は最小（後段で恒久化判断）。

## Test Strategy

- [ ] 上記コマンドを 3 回実行し、SIGSEGV 発生回数を計測
- [ ] 002 のベースラインと比較し、抑制効果（passed/failed/errors の数値変化）をレポート化
- [ ] 抑制効果ありの場合 → 仮説 1 を「真寄り」と判定
- [ ] 抑制効果なしの場合 → 仮説 2/3/4/5 へ重みを移す

## Implementation Notes

- 参照すべき既存コード: なし
- 実装のヒント: 結果は `reports/poc-objc-2026-04-2X.md` にサマリで残す
- 注意事項: この環境変数は Apple 非推奨の警告抑制。本 Plan で恒久化する場合は conftest で **macOS 限定** で設定し、その旨をコメントに明記する

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/poc-objc-2026-04-2X.md`
- 変更: なし（POC 段階では conftest を変更しない）
- テスト: なし（POC タスク）
