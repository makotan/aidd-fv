---
id: "020"
title: "最終 verify フルラン × 3"
status: done
priority: 2
dependencies: ["018"]
estimated_complexity: medium
---

# Task: 最終 verify フルラン × 3

## Goal

採用構成 (xdist 単独 / xdist + upgrade のいずれか) で **最終フルラン × 3** を実施し、Tier 判定を確定させる。本タスクの結果が Plan の最終 DoD 判定となる。

**入力経路**:
- 018 が Tier 1/2 達成 → 018 で確定した xdist 構成のまま再 3 ラン
- 019 が効果あり → upgrade 後構成で 3 ラン
- 019 が Tier 3 撤退判定 → **本タスクはスキップ** し 021 へ進む

## Interfaces

```bash
# 採用構成の確認
uv pip list | grep -E "(textual|pytest-asyncio|pytest-xdist)"

# 3 ラン
for i in 1 2 3; do
  time uv run pytest -n auto --dist=loadfile -p no:cacheprovider 2>&1 \
    | tee "reports/final-xdist-run-$i.log"
done

# 集計レポート作成
# reports/verify-xdist-final-2026-04-27.md にまとめる
```

> 🟡 ベースライン後の最終確認

### addopts への組み込み (Tier 1 達成時のみ)

3 ランすべて SIGSEGV 0 / pass の場合は `pyproject.toml` の `[tool.pytest.ini_options].addopts` に `-n auto --dist=loadfile` を追加し、以降のローカル実行でデフォルト挙動にする。

```toml
[tool.pytest.ini_options]
addopts = "--tb=short -n auto --dist=loadfile"   # 🔵 Tier 1 達成時のみ追加
```

> Tier 2 達成時は addopts には書かず、`docs/dev/notes/` の運用ガイドに「xdist 推奨」を明記する形に留める。

## Test Strategy

- [ ] 3 ランすべての log が保存される
- [ ] passed / failed / errors / SIGSEGV / 所要時間の表が `reports/verify-xdist-final-2026-04-27.md` に記録される
- [ ] Tier 判定 (1 / 2 / 3) が明示される
- [ ] Tier 1 の場合のみ addopts に組み込み、Tier 2/3 では addopts を変更しない
- [ ] 旧版 verify-final と同じ表構造で比較できる

## Decision Gate (020 完了条件)

| 条件 | 判定 | 後処理 |
|------|------|--------|
| 3 ラン SIGSEGV 0 / failed 0 / errors 0 | **Tier 1** | addopts 追加 → 021 へ |
| 3 ラン SIGSEGV ≤ 5 / retry でグリーン化可 | **Tier 2** | addopts 変更なし、運用ガイド追記 → 021 へ |
| 上記未達 | **Tier 3** | 採用構成を revert、known limitation として 021 へ |

## Implementation Notes

- 参照: `reports/verify-final-2026-04-27.md` の旧形式、`reports/findings-2026-04-27.md` のリファレンス値
- ヒント: `final-xdist-run-{1,2,3}.log` の命名は旧版 `final-run-{1,2,3}.log` と区別するため
- 注意: Tier 1 達成しても CI 未整備のため addopts 変更はローカル開発体験のみに影響。CI 整備時は 021 のメモ参照

## Files

- 新規: `reports/final-xdist-run-1.log`, `reports/final-xdist-run-2.log`, `reports/final-xdist-run-3.log`, `reports/verify-xdist-final-2026-04-27.md`
- 変更: `pyproject.toml` (Tier 1 達成時のみ)
- テスト: 全テスト 3 ラン (測定対象)

## Abort criteria

- 1 ラン目で baseline + 30% (≈ 215s) を超えたら 2/3 ラン目を実行せず Tier 3 撤退として 021 へ
- 1 ラン目で SIGSEGV が baseline (23) を超えたら即時撤退、採用構成 revert
- 3 ラン間で SIGSEGV のばらつきが 10 件以上 → Tier 1 とは判定せず Tier 2 候補として扱う

## Notes

- 2026-04-27: タスク 019 で **Tier 3 撤退判定** が確定 (textual 8.2.4 / pytest-asyncio 1.3.0 ともに pyproject 制約上 patch 最新で実質 upgrade 余地なし、018 worst case との SIGSEGV 差分も 4 件で「5 件以上の減少」基準未達)。Plan の Decision Gate に従い本タスク 020 は **スキップ** とし、021 (RCA + ポリシードキュメント整備) へ直接接続する。
- 採用構成は 018 時点のまま据え置き: pytest-xdist>=3.6 (3.8.0 install) を dev 依存に追加、addopts は変更せず、`-n auto --dist=loadfile` は運用ガイド (`docs/dev/notes/pytest-xdist-policy.md`) で推奨コマンドとして案内する。
- 本タスクのスキップは「実行せず done」扱い (記録タスク的クローズ)。`reports/final-xdist-run-{1,2,3}.log` および `reports/verify-xdist-final-2026-04-27.md` は生成しない。最終 verify の数値根拠は `reports/verify-xdist-2026-04-27.md` (018) と `reports/upgrade-poc-2026-04-27.md` (019) を参照。
