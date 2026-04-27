---
id: "012"
title: "DoD 検証: フルラン 3 回連続で SIGSEGV 0 件・全 pass"
status: done
priority: 1
dependencies: ["011"]
estimated_complexity: low
---

# Task: DoD 検証: フルラン 3 回連続で SIGSEGV 0 件・全 pass

## Goal

Plan の DoD「`uv run pytest` フルランで SIGSEGV 0 件・全 pass を 3 回連続再現」を達成する。

## Interfaces

```bash
for i in 1 2 3; do
  uv run pytest 2>&1 | tee "docs/dev/plans/pytest-subprocess-flakiness/reports/final-run-$i.log"
done
```

> 🔵 002 のベースラインと同一コマンドで比較する。

## Test Strategy

- [ ] 3 回中 3 回とも `passed` = ベースラインの `passed + failed + errors` に一致（数式: 元 776+4+19=799 が全て passed になる想定）
- [ ] 各ログ内に `SIGSEGV` / `Fatal Python error` / `signal 11` が 0 件
- [ ] `coroutine 'DirectoryTree.watch_path' was never awaited` 警告の発生数を集計し、ベースラインと比較
- [ ] 所要時間を集計し、ベースライン (165s) からの増分が 100s 以内に収まること（許容: 250s 程度）
- [ ] 上記が達成されない場合は 005/006 の POC 結果に戻り、案E (Textual teardown 強化) など追加施策を検討

## Implementation Notes

- 参照すべき既存コード: 002 のベースラインログ、本 Plan で導入済みの conftest 変更
- 実装のヒント: 3 回中 1 回でも fail した場合は 004-006 の POC 結果から「次に試す案」を再選定し、別タスクで継続
- 注意事項: 開発機固有の他プロセス負荷の影響を排除するため、Activity Monitor で重い処理が走っていないことを確認してから実施

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/final-run-1.log` 等 3 ファイル
- 変更: なし
- テスト: フルラン 3 回
