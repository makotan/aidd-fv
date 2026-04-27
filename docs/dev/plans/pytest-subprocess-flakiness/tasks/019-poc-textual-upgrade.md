---
id: "019"
title: "Textual / pytest-asyncio patch upgrade POC (条件付)"
status: done
priority: 3
dependencies: ["018"]
estimated_complexity: medium
---

# Task: Textual / pytest-asyncio patch upgrade POC (条件付)

## Goal

018 で Tier 1/2 未達の場合のみ実行する保険 POC。仮説 H5 (asyncio loop / threading 累積) が真であれば、Textual / pytest-asyncio の patch upgrade で event loop 管理が改善されて SIGSEGV が減る可能性を検証する。

**実行条件**: 018 が Tier 1/2 未達と判定された場合のみ。Tier 1/2 達成時は **本タスクをスキップして 020 へ** 進む。

## Interfaces

```bash
# 現バージョン確認
uv pip list | grep -E "(textual|pytest-asyncio)"

# patch upgrade (major/minor は据え置き)
uv add --dev "textual>=8.0,<9.0" --upgrade
uv add --dev "pytest-asyncio>=1.3,<2.0" --upgrade
uv sync

# 検証 (017 と同じコマンド)
time uv run pytest -n auto --dist=loadfile -p no:cacheprovider 2>&1 \
  | tee reports/upgrade-poc-1.log
```

> 🟡 patch upgrade のみ。major/minor アップは別 Plan 扱い

## Test Strategy

- [ ] upgrade 前後のバージョンを `reports/upgrade-poc-2026-04-27.md` に記録
- [ ] upgrade 後 1 ラン分の SIGSEGV / passed / 所要時間を記録
- [ ] upgrade 効果あり (SIGSEGV が 018 比で 5 以上減少) → 020 へ進み 3 ラン検証
- [ ] upgrade 効果なし → Tier 3 (撤退) と判定し 020 をスキップして 021 へ

## Decision Gate (019 → 020 / 021)

| 条件 | 次タスク |
|------|----------|
| upgrade 後 SIGSEGV 0 件 | → 020 (3 ラン検証で Tier 1 確認) |
| upgrade 後 SIGSEGV 5 件以下 | → 020 (Tier 2 候補として 3 ラン検証) |
| upgrade 効果なし (018 比で 5 件以上減少していない) | → **Tier 3 撤退**。020 をスキップして 021 へ |
| upgrade で baseline よりさらに悪化 | → 即時 revert (`uv add` で旧版固定)、Tier 3 として 021 へ |

## Implementation Notes

- 参照: `reports/findings-2026-04-27.md` の H5 仮説、`pyproject.toml` の現バージョン制約
- ヒント: patch upgrade のみに限定し、breaking change を避ける。動作不安定なら即 revert
- 注意: 本タスクで採用したバージョン更新は **020 完了時点で残置するか revert するか確定** すること。中途半端な状態で Plan を閉じない

## Files

- 新規: `reports/upgrade-poc-1.log`, `reports/upgrade-poc-2026-04-27.md`
- 変更: `pyproject.toml`, `uv.lock` (POC 中。020 で残置/revert を確定)
- テスト: 全テスト 1 ラン (測定対象)

## Abort criteria

- upgrade 後 `--collect-only` で test 数が baseline と異なる → 即時 revert
- upgrade 後 1 ラン目の所要時間が baseline + 50% を超える → 即時 revert (大きな regression)
- upgrade 後 SIGSEGV 件数が baseline (23) を超える → 即時 revert、Tier 3 撤退として 021 へ
