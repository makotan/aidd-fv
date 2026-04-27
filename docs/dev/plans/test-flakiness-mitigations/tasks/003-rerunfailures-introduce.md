---
id: "003"
title: "pytest-rerunfailures 導入で SIGSEGV を 1 回リトライ吸収"
status: done
priority: 2
dependencies: ["002"]
estimated_complexity: low
---

# Task: pytest-rerunfailures 導入で SIGSEGV を 1 回リトライ吸収

## Goal

`pytest-rerunfailures` を dev 依存に追加し、`--reruns 1 --only-rerun "Signals.SIGSEGV"` で確率的 SIGSEGV を 1 回リトライで吸収する運用を確立する。これは Tier 2 (許容) 相当の運用化に相当する。

## Interfaces

```toml
# pyproject.toml
[dependency-groups.dev]
# += ["pytest-rerunfailures>=14"]   # 🔵 公式・成熟プラグイン
```

```bash
# 推奨実行コマンド (002 完了後)
uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider                            # 🟡 SIGSEGV 専用 retry

# CI 用拡張 (リトライ回数を増やす)
uv run pytest -n auto --dist=loadgroup \
  --reruns 2 --only-rerun "Signals.SIGSEGV|Signals.SIGABRT" \
  -p no:cacheprovider                            # 🔴 CI で安定性を最優先する場合
```

> 信号機: `--only-rerun` に正規表現を渡せる仕様は 🟡 (要確認)。

## Test Strategy

- [ ] `uv add --dev pytest-rerunfailures` が成功し、`pyproject.toml` に追加される
- [ ] `uv run pytest --version` でプラグインが認識される
- [ ] **意図的 SIGSEGV テスト**: 一時的に `os.abort()` を叩く throwaway テストで `--reruns 1` が動作することを確認 (検証後にテストは削除)
- [ ] xdist との併用が動作する: worker プロセスごと死んだケースでも rerun が発火する
- [ ] フルラン `uv run pytest -n auto --dist=loadgroup --reruns 1 --only-rerun "Signals.SIGSEGV" -p no:cacheprovider` が 1 ラン pass する
- [ ] retry 発生件数が 0〜3 件程度に収まる (旧 baseline SIGSEGV 平均 2.7 + 003 までの効果で減少しているはず)

### 検証コマンド

```bash
uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider 2>&1 | tee \
  docs/dev/plans/test-flakiness-mitigations/reports/rerun-verify-$(date +%Y-%m-%d).log
```

## Abort criteria

- xdist + rerunfailures の組み合わせが起動時にエラーを出したら撤退して 004 へ進む（rerun は使わない構成）
- フルラン所要時間がリトライ込みで baseline (27s) + 100% (≈ 54s) を超えたらリトライ範囲を絞る
- retry 発生件数が baseline SIGSEGV (平均 2.7) を **大きく** 超える場合（10 件以上）は rerun が雑音化しているので閾値再考

## Implementation Notes

- 参照すべき既存コード: `pyproject.toml [dependency-groups.dev]` (現在の dev 依存リスト)
- 実装のヒント:
  - `pytest-rerunfailures` の `--only-rerun` は エラーメッセージ正規表現マッチ。SIGSEGV の場合 pytest はテスト結果を `Failed: ... Signals.SIGSEGV` の形式で報告するため `Signals.SIGSEGV` で拾える
  - xdist との併用は公式サポートあり (worker プロセス単位の retry 含む)
  - `--reruns 1` は **テスト関数単位** の retry。プロセス全滅のケースは xdist 側の retry 機能 (`--max-worker-restart`) と組み合わせる必要があるかもしれない
- 注意事項:
  - `addopts` には追加せず、**運用ガイド (`pytest-xdist-policy.md`) でコマンドラインに明示** する方針を維持（旧 Plan の運用方針継承）
  - rerun 過多はテストの品質劣化を隠す。`reports/rerun-verify-*.log` を残して可視化する

## Files

- 新規: `docs/dev/plans/test-flakiness-mitigations/reports/rerun-verify-YYYY-MM-DD.log`
- 変更:
  - `pyproject.toml` (`[dependency-groups.dev]` への追加)
  - `uv.lock` (uv add 実行で自動更新)
  - `docs/dev/notes/pytest-xdist-policy.md` (rerun コマンド例を追記)
- テスト: なし (本タスクは依存追加 + 運用検証のみ)
