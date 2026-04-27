---
id: "004"
title: "フルラン × 3 連続検証で Tier 1/2 を判定"
status: done
priority: 1
dependencies: ["003"]
estimated_complexity: low
---

# Task: フルラン × 3 連続検証で Tier 1/2 を判定

## Goal

001〜003 の効果を **フルラン × 3 連続** で検証し、Tier 1 (SIGSEGV 0 × 3) / Tier 2 (≤ 1 / リトライで全グリーン) / 未達 のいずれに着地したかを判定する。本タスクは Phase A の **gate** として動作し、Tier 1 達成なら 007 へ直行、未達なら Phase B (005, 006 の PoC) へ分岐する。

## Interfaces

```bash
# 検証コマンド (3 連続で実行)
for i in 1 2 3; do
  echo "=== run $i ==="
  uv run pytest -n auto --dist=loadgroup \
    --reruns 1 --only-rerun "Signals.SIGSEGV" \
    -p no:cacheprovider \
    2>&1 | tee docs/dev/plans/test-flakiness-mitigations/reports/fullrun-${i}-$(date +%Y-%m-%d).log
done
```

## Test Strategy

各ランで以下を計測:

- [ ] 所要時間 (秒)
- [ ] passed / failed / errors / skipped 件数
- [ ] SIGSEGV 件数（リトライ前 / リトライ後 の両方）
- [ ] retry 発生件数
- [ ] worker 別 SIGSEGV 分布 (gw0〜gwN)

### 判定基準

| 結果パターン | Tier | 次アクション |
|------------|------|------------|
| SIGSEGV 0 / 0 / 0 (3 ラン全て 0) | **Tier 1** | 007 へ直行 (Plan クローズ) |
| SIGSEGV ≤ 1 / リトライ後 0 / 0 / 0 | **Tier 2** | 005/006 の実施可否をユーザーに確認 |
| SIGSEGV > 1 or リトライ後も failed あり | **未達** | 005 (asyncio session scope) を先に実施 |

### サマリレポート出力

- [ ] `reports/fullrun-summary-YYYY-MM-DD.md` に 3 ラン結果を表形式で集約
- [ ] 旧 Plan baseline (平均 SIGSEGV 2.7、最悪 8) との比較を記載
- [ ] 判定結果と次タスクを明記

## Abort criteria

- 1 ラン目で SIGSEGV が baseline 最悪値 (8) を超えたら 2 ラン目以降は実施せず、原因調査
- 所要時間が baseline (27s) + 100% (≈ 54s) を超えるランが 2 回連続したら設定を見直す

## Implementation Notes

- 参照すべき既存コード:
  - 旧 Plan verify レポート: `docs/dev/plans/pytest-subprocess-flakiness/reports/verify-xdist-2026-04-27.md`
  - 旧 Plan final レポート: `docs/dev/plans/pytest-subprocess-flakiness/reports/verify-final-2026-04-27.md`
- 実装のヒント:
  - 3 ラン間で間隔を空ける必要はない（連続実行で OK）
  - SIGSEGV 件数のカウントは pytest 出力末尾の `Failed` 行 + `Signals.SIGSEGV` を grep で集計
  - retry 発生は `pytest-rerunfailures` の `RERUN` キーワードで検出可能
- 注意事項:
  - 本タスクは「測定タスク」であり、コードを変更しない。004 で何かを直したくなったら別タスクに切り出す
  - 003 までで `addopts` を変更していないため、コマンドラインで `-n auto --dist=loadgroup --reruns 1` を明示する必要がある

## Files

- 新規:
  - `docs/dev/plans/test-flakiness-mitigations/reports/fullrun-1-YYYY-MM-DD.log`
  - `docs/dev/plans/test-flakiness-mitigations/reports/fullrun-2-YYYY-MM-DD.log`
  - `docs/dev/plans/test-flakiness-mitigations/reports/fullrun-3-YYYY-MM-DD.log`
  - `docs/dev/plans/test-flakiness-mitigations/reports/fullrun-summary-YYYY-MM-DD.md`
- 変更: なし
- テスト: なし (本タスクは検証のみ)
