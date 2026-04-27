---
id: "002"
title: "再現手順を Plan に記録（3 回連続フルラン）"
status: done
priority: 1
dependencies: ["001"]
estimated_complexity: low
---

# Task: 再現手順を Plan に記録（3 回連続フルラン）

## Goal

SIGSEGV を**現状で安定再現**できる手順を確定し、Plan ディレクトリ内のレポートに記録する。これが Phase B/C 後の DoD 達成判定 (012) のベースライン比較対象になる。

## Interfaces

新規スクリプトは作らない。再現は手動コマンドで実施し、結果を Markdown に残す。

```bash
# 再現コマンド (3 回連続)
for i in 1 2 3; do
  uv run pytest 2>&1 | tee "docs/dev/plans/pytest-subprocess-flakiness/reports/baseline-run-$i.log"
done
```

> 🔵 既存の `uv run pytest` のみ使用。新規依存・スクリプトは作らない。

## Test Strategy

- [ ] 3 回連続で実行し、3 ログファイルが生成される
- [ ] 各ログ末尾の `passed / failed / errors` 数値を Markdown に転記する
- [ ] 失敗テストファイル名を抽出し、6 ファイル想定とのズレが無いか確認
- [ ] 各ログ内に `SIGSEGV` または `Fatal Python error` 文字列が含まれることを `grep` で確認しレポート化

## Implementation Notes

- 参照すべき既存コード: `docs/dev/plans/ai-settings-edit-ui/reports/verify-2026-04-27.md`（前回フルラン結果のフォーマット参考）
- 実装のヒント: ベースライン記録は `reports/baseline-2026-04-2X.md` に集計表で残す。生ログは `.log` で同フォルダに置くが、コミット対象から除外する場合は `.gitignore` 追記を検討
- 注意事項: 3 回中 1 回でも全 pass してしまう可能性あり（flakiness の本質）。その場合は 005 で扱うリーク累積仮説の比重を上げる旨をレポートに明記する

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/baseline-2026-04-2X.md`
- 変更: なし
- テスト: なし（記録タスク）
