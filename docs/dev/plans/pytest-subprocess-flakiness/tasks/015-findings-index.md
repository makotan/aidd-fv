---
id: "015"
title: "findings 学びインデックスを整備"
status: done
priority: 1
dependencies: ["013"]
estimated_complexity: low
---

# Task: findings 学びインデックスを整備

## Goal

旧版 (Phase A〜D) で得たすべての知見・確定事項・棄却仮説・残存仮説を `reports/findings-2026-04-27.md` に集約し、改訂版 plan.md がそこをリンク参照する形にする。RCA の二重管理を避けるための土台。

## Interfaces

```markdown
# reports/findings-2026-04-27.md
## 確定したこと
## 棄却された仮説
## 補強された仮説
## 未確定 (本改訂で検証する)
## 次に検証すること
## 数値リファレンス
## 関連レポート
```

> 🔵 既存 reports/ への相対リンクで完結。新規ロジックなし

## Test Strategy

- [ ] `reports/findings-2026-04-27.md` が存在する
- [ ] plan.md (改訂版) からリンクされている
- [ ] 旧 verify-final レポートの内容が損失なく取り込まれている
- [ ] 確定/未確定/次にやることの 3 区分が明確に分かれている

## Implementation Notes

- 参照: `reports/verify-final-2026-04-27.md`, `reports/baseline-2026-04-27.md`, `reports/poc-*.md`
- ヒント: 旧版で本ファイルをすでに先行作成済み。中身に齟齬がないかレビューする位置付け
- 注意: RCA を plan.md 本体に書き戻さない。リンクで参照させる

## Files

- 新規: `docs/dev/plans/pytest-subprocess-flakiness/reports/findings-2026-04-27.md`
- 変更: `docs/dev/plans/pytest-subprocess-flakiness/plan.md` (リンク追加)
- テスト: なし (記録タスク)

## Abort criteria

- 該当なし (記録タスクのため)
