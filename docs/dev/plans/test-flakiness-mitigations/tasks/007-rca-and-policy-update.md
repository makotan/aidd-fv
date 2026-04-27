---
id: "007"
title: "RCA まとめと運用ポリシー更新で Plan クローズ"
status: done
priority: 3
dependencies: ["004"]
estimated_complexity: low
---

# Task: RCA まとめと運用ポリシー更新で Plan クローズ

## Goal

001〜006 (実施した範囲) の効果を総括し、`docs/dev/notes/pytest-xdist-policy.md` を最新の推奨コマンドに更新する。最終 Tier 判定 (1/2/3) を記録し、Plan をクローズする。

## Interfaces

```markdown
# docs/dev/notes/pytest-xdist-policy.md (更新後)

## 推奨実行コマンド (test-flakiness-mitigations 適用後)

uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider

## Tier 1/2/3 判定履歴

- 2026-04-27 (旧 Plan): Tier 3 (SIGSEGV 平均 2.7)
- YYYY-MM-DD (本 Plan 完了): Tier ? (SIGSEGV 平均 ?)
```

> 信号機: 内容は 004/005/006 の結果次第 (🔵 後付け)

## Test Strategy

- [ ] `reports/rca-final-YYYY-MM-DD.md` を作成し、本 Plan の各タスクの効果を表形式で集約
- [ ] `docs/dev/notes/pytest-xdist-policy.md` を最新コマンドに更新
- [ ] 旧 Plan (`pytest-subprocess-flakiness/plan.md`) の Cross-cutting Followups の状況を更新（本 Plan で消化済みか、別 Plan に切り出すか）
- [ ] 本 Plan の `plan.md` 冒頭に最終 Tier 判定を追記 (旧 Plan の revision header と同じスタイル)
- [ ] Tier 1 達成時: 005/006 が未実施なら「Tier 1 達成のためスキップ」と記録
- [ ] Tier 2/3 着地時: 「Textual 8→9 minor upgrade Plan」を別 Plan として切り出すか、Cross-cutting Followups に残すかを判断

### 最終レポートのフォーマット

```markdown
# RCA: test-flakiness-mitigations 最終結果

## 入力 baseline
- 旧 Plan Tier 3: SIGSEGV 平均 2.7 / 最悪 8 (3 ラン)

## 適用施策と効果

| Task | 施策 | SIGSEGV 平均 (3 ラン) | 改善幅 |
|------|------|---------------------|-------|
| 001 | subprocess 直呼び排除 | ? | ? |
| 002 | xdist_group 分散 | ? | ? |
| 003 | rerunfailures retry | ? | ? |
| 005 | asyncio session scope | ? | ? (PoC) |
| 006 | subprocess warmup | ? | ? (PoC) |

## 最終 Tier 判定
- Tier ? (SIGSEGV 平均 ?, 最悪 ?)

## 残課題
- ...
```

## Abort criteria

なし (本タスクは記録・整理のみで破壊的操作を含まない)

## Implementation Notes

- 参照すべき既存コード:
  - 旧 Plan の `reports/findings-2026-04-27.md` (旧 RCA フォーマット)
  - 旧 Plan の `notes/pytest-xdist-policy.md` (現行運用ポリシー)
- 実装のヒント:
  - Tier 1 達成時: シンプルに「Tier 1 達成」を記録するだけで完了
  - Tier 2/3 着地時: 残課題 (Textual upgrade、別アプローチ等) を Cross-cutting Followups にきっちり書き残す
  - 旧 Plan では revision 2 で改訂履歴をフロントに置いた。本 Plan も同様のスタイルで「Plan クローズ」ヘッダを冒頭に追加
- 注意事項:
  - レポートは事実ベースで書き、感想や憶測は分離する
  - 005/006 の PoC が失敗した場合、その失敗もきちんと記録する (将来の Plan が同じ罠にハマらないように)

## Files

- 新規: `docs/dev/plans/test-flakiness-mitigations/reports/rca-final-YYYY-MM-DD.md`
- 変更:
  - `docs/dev/plans/test-flakiness-mitigations/plan.md` (冒頭に最終 Tier 判定を追記)
  - `docs/dev/notes/pytest-xdist-policy.md` (推奨コマンド更新)
  - `docs/dev/plans/pytest-subprocess-flakiness/plan.md` (Cross-cutting Followups の状況更新、関連リソースに本 Plan へのリンク追加)
- テスト: なし
