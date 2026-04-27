# Textual / pytest-asyncio Upgrade POC Report (Task 019)

- 実施日: 2026-04-27
- 関連タスク: `tasks/019-poc-textual-upgrade.md`
- 仮説: H5 (asyncio loop / threading 累積)

## upgrade 前後バージョン

| パッケージ | before | after | 差分 |
|-----------|--------|-------|------|
| textual | 8.2.4 | 8.2.4 | 変化なし (8.x patch 最新) |
| pytest-asyncio | 1.3.0 | 1.3.0 | 変化なし (1.3.x patch 最新) |
| pytest-xdist | 3.8.0 | 3.8.0 | 対象外 |

> 補足: `pyproject.toml` の制約 `textual[syntax]>=8.2,<9` および `pytest-asyncio>=1.3,<2.0` に対し、PyPI で利用可能な最新の patch リリースは textual 8.2.4 / pytest-asyncio 1.3.0。`uv add --dev ... --upgrade` 実行後もバージョンに変化なし (anthropic と hermes-agent の transitive 更新のみ発生)。**事実上 upgrade 余地が無かった**。

## 1 ラン結果 (`reports/upgrade-poc-1.log`)

```
$ time uv run pytest -n auto --dist=loadfile -p no:cacheprovider
================== 802 passed, 4 warnings, 4 errors in 27.21s ==================
real    0m28.280s
user    2m01.150s
sys     0m20.700s
```

| 指標 | 値 |
|------|----|
| 所要時間 (real) | 28.28s |
| passed | 802 |
| failed | 0 |
| errors | 4 |
| SIGSEGV (grep "SIGSEGV") | 4 |
| collect-only test count | 806/808 (baseline 一致) |

エラー詳細 (全て同一の `tmp_git_repo` fixture から発生):

- `tests/test_diff_view_e2e.py::test_diff_tab_shows_side_by_side_on_wide_terminal`
- `tests/test_diff_view_e2e.py::test_diff_tab_scope_switching`
- `tests/test_diff_view_e2e.py::test_diff_tab_mode_toggle`
- `tests/test_diff_view_e2e.py::test_diff_tab_narrow_terminal_forces_inline`

エラー原因: `subprocess.run(['git', 'init', '-b', 'main'])` が `Signals.SIGSEGV: 11` で die。Plan の baseline と同じ症状。

## 018 との比較

| ラン | passed | errors | SIGSEGV | 所要時間 |
|------|--------|--------|---------|---------|
| 018 Run 1 | 806 | 0 | 0 | 28.6s |
| 018 Run 2 (worst) | 798 | 4 | 8 | 25.8s |
| 018 Run 3 | 806 | 0 | 0 | 26.4s |
| 019 Run 1 | 802 | 4 | **4** | 28.28s |

- 018 Run 2 (worst case) 比: SIGSEGV 8 → 4 (4 件減少)
- 018 平均 (8/3 ≈ 2.67) 比: 4 件は中央値より悪化に近い
- baseline (Plan の 23 件) からは大幅に下回る

## Abort criteria チェック

- [x] collect-only test 数 baseline と一致 (806/808)
- [x] 所要時間 baseline +50% 以下 (28.28s vs 28.6s, -1%)
- [x] SIGSEGV baseline (23) を超えない (4 < 23)

→ abort 条件には該当せず。

## Decision Gate 判定

タスク本文 Decision Gate 表:

| 条件 | 該当? |
|------|-------|
| upgrade 後 SIGSEGV 0 件 | × (4 件) |
| upgrade 後 SIGSEGV 5 件以下 | ○ (4 件) |
| upgrade 効果なし (018 比 5 件以上減少していない) | ○ (4 件減少 < 5) |
| upgrade で baseline よりさらに悪化 | × |

複数の条件が同時に該当するが、**実質 upgrade が発生していない**ことが本 POC の核心的事実である。バージョンに差が無い以上、SIGSEGV 件数の変動は upgrade 効果ではなく、タスク 018 で観測された通常のラン間バリアンスとみなすのが妥当。

**判定**: **Tier 3 撤退、021 (調査打ち切り判断レポート) へ進む**

理由:
1. 該当 patch range において upgrade 余地が存在しない (現バージョン = 最新 patch)
2. ラン間バリアンスを upgrade 効果と区別できないため、3 ラン検証 (020) を実施しても仮説 H5 の検証にはならない
3. major/minor アップは別 Plan 扱い (タスク本文の制約)

## 採用構成 / revert 状況

- **採用構成**: 現状の 8.2.4 / 1.3.0 を残置
- **revert 不要**: 実質的なバージョン変更が発生していないため、`pyproject.toml` の制約は変更なしのまま据え置き
- transitive 更新 (anthropic 0.96.0 → 0.97.0, hermes-agent commit 更新) は残存。これらは今回の POC 対象外であり、巻き戻し不要と判断

## 次タスク

**021 (Tier 3 撤退判断レポート)** へ進む。

H5 仮説 (asyncio loop / threading 累積) の検証は、本 patch 範囲内では実施不能であることが判明した。021 では本 Plan を調査打ち切り判断としてまとめ、major/minor upgrade を含む追加調査の必要性を別 Plan として切り出すかを評価する。

## 生成ファイル

- `docs/dev/plans/pytest-subprocess-flakiness/reports/upgrade-poc-1.log`
- `docs/dev/plans/pytest-subprocess-flakiness/reports/upgrade-poc-2026-04-27.md` (本ファイル)
