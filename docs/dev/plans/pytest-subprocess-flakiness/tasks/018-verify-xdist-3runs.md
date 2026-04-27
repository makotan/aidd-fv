---
id: "018"
title: "pytest-xdist フルラン × 3 (Tier 1/2 判定 gate)"
status: done
priority: 2
dependencies: ["017"]
estimated_complexity: medium
---

# Task: pytest-xdist フルラン × 3 (Tier 1/2 判定 gate)

## Goal

017 で sanity が通った xdist 構成で **フルラン × 3** を実行し、3-tier DoD のどこを達成したか判定する。本タスクが Phase E の **分岐 gate**。Tier 1/2 達成なら 020 へ、未達なら 019 へ進む。

## Interfaces

```bash
# 3 連続実行 (017 で確定した -n / --dist 値を使用)
for i in 1 2 3; do
  time uv run pytest -n auto --dist=loadfile -p no:cacheprovider 2>&1 \
    | tee "reports/xdist-run-$i.log"
done

# 集計
for i in 1 2 3; do
  echo "=== run $i ==="
  grep -E "passed|failed|error" "reports/xdist-run-$i.log" | tail -3
  grep -c "Fatal Python error: Segmentation fault" "reports/xdist-run-$i.log"
done
```

> 🟡 3 ラン全データを保存し、Tier 判定の根拠とする

## Test Strategy

- [ ] 3 ランすべての log が `reports/xdist-run-{1,2,3}.log` に保存される
- [ ] 各 run の passed / failed / errors / SIGSEGV を表に集計する
- [ ] 3 ラン間の決定論性 (ばらつき) を評価する (例: SIGSEGV が 0/0/0 か 0/2/0 か)
- [ ] 3-tier 判定を `reports/verify-xdist-2026-04-27.md` にまとめる

## Decision Gate (018 → 019 / 020)

| 条件 | Tier 判定 | 次タスク |
|------|----------|----------|
| 3 ランすべて SIGSEGV 0 / failed 0 / errors 0 | **Tier 1 達成** | → 020 (最終 verify。本タスクと同等内容を別 sanity 構成で再確認) |
| 各 run の SIGSEGV ≤ 5 で retry 1 回でグリーン化可能 | **Tier 2 達成** | → 020 (retry 戦略をどこまで採用するか合わせて判断) |
| 上記いずれも未達 | **Tier 1/2 未達** | → 019 (Textual upgrade POC) へ分岐 |
| baseline より悪化 | **逆効果** | → 即時撤退、xdist 関連変更をリバートして 019 へ |

## Implementation Notes

- 参照: `reports/findings-2026-04-27.md` の数値リファレンス、`reports/verify-final-2026-04-27.md` の旧 DoD 形式
- ヒント: 旧版の `final-run-{1,2,3}.log` と同様のフォーマットで保存し、後の比較を容易にする
- 注意: 本タスク完了時点で **必ず** Tier 判定をテキストで明示する (Tier 1 / Tier 2 / 未達)。判定なしで 019/020 のどちらかに進むことを禁止
- 旧版で 010 が 012 (verify) より先に done 扱いされた事故の再発防止: 本タスクは log 取得だけで完了扱いせず、verify レポートまで書いて初めて done

## Files

- 新規: `reports/xdist-run-1.log`, `reports/xdist-run-2.log`, `reports/xdist-run-3.log`, `reports/verify-xdist-2026-04-27.md`
- 変更: なし
- テスト: 全テスト 3 ラン (測定対象)

## Abort criteria

- どれか 1 ランで所要時間が baseline (165s) + 30% (≈ 215s) を超えたら 2 ラン目以降を実行せず 019 へ分岐
- どれか 1 ランで SIGSEGV 件数が baseline (23) を超えたら即時停止、xdist 関連設定をリバートして 019 へ
- 3 ラン間で SIGSEGV 件数が 10 件以上ばらついた場合、決定論性なしと判断して結果を Tier 2 未満として扱う
