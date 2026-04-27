---
id: "021"
title: "RCA 更新 + ポリシードキュメント整備"
status: done
priority: 3
dependencies: ["020"]
estimated_complexity: low
---

# Task: RCA 更新 + ポリシードキュメント整備

## Goal

Phase E 全体の結果を反映して以下を整備し、Plan をクローズする:

1. `findings-2026-04-27.md` を最新化 (Phase E の確定事項を追記)
2. Tier 判定に応じて `docs/dev/notes/pytest-xdist-policy.md` を作成 (運用ガイド)
3. 旧版 `verify-final-2026-04-27.md` 形式と同じ最終 verify レポートが揃っていることを確認
4. 横展開チケット候補 (Cross-cutting Followups) を 1〜2 個切り出すかを判断

## Interfaces

### 1. findings 更新 (差分追記)

```markdown
# reports/findings-2026-04-27.md (差分)
## Phase E 結果 (追記)
- 案G (pytest-xdist `-n auto --dist=loadfile`) の効果: [Tier 1/2/3 のいずれか]
- 案H (Textual/pytest-asyncio upgrade) の効果: [採用 / 不採用 / 未実行]
- 採用構成: [pyproject.toml に何が残ったか]
```

### 2. ポリシードキュメント (Tier に応じて分岐)

```markdown
# docs/dev/notes/pytest-xdist-policy.md
## 推奨実行コマンド
[Tier 1: `uv run pytest` (addopts に xdist 設定済)]
[Tier 2: `uv run pytest -n auto --dist=loadfile` 推奨。retry は `pytest-rerunfailures` 検討]
[Tier 3: 6 ファイルを別ジョブで個別実行する。推奨コマンド省略]

## 既知の制約
- macOS Apple Silicon では os.fork() が SIGSEGV を起こすため pytest-forked は使わない (旧版で確認済)
- xdist の `--dist=loadfile` を使うこと (`loadgroup` は group hint 必須で運用負荷が高い)

## CI 整備時の参照
[Tier 3 の場合のみ: 6 ファイル分離マトリクスのスケッチ]
```

### 3. 横展開チケット候補

plan.md の "Cross-cutting Followups" にあるリストから、本 Plan 完了後に着手する候補を 1〜2 個まで絞り、TODO を残す。

> 🟡 ドキュメント整備のみ。実装変更なし

## Test Strategy

- [ ] `findings-2026-04-27.md` に Phase E の結果が追記されている
- [ ] `docs/dev/notes/pytest-xdist-policy.md` が Tier に応じた内容で作成されている
- [ ] 旧版 014 で作成した `ci-pytest-considerations.md` と整合性が取れている (重複や矛盾なし)
- [ ] plan.md の Phase E が 完了マーク付きで更新されている
- [ ] 横展開チケット候補が 1〜2 個に絞り込まれている

## Implementation Notes

- 参照: `reports/verify-xdist-final-2026-04-27.md`, `docs/dev/notes/ci-pytest-considerations.md`
- ヒント: Tier 3 撤退時は前向きな表現で「制約」として記録する (失敗ではなく known limitation)
- 注意: 横展開チケットを 3 個以上切り出さない (本人 1 名運用のため、消化できないものは増やさない)

## Files

- 新規: `docs/dev/notes/pytest-xdist-policy.md`
- 変更: `docs/dev/plans/pytest-subprocess-flakiness/reports/findings-2026-04-27.md`, `docs/dev/plans/pytest-subprocess-flakiness/plan.md`
- テスト: なし (記録タスク)

## Abort criteria

- 該当なし (記録タスクのため)。ただし 020 で Tier 3 撤退となった場合は本タスクで policy をしっかり書くこと (将来の再挑戦時の出発点になる)
