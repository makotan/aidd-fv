# Verify: xdist 3-run full sweep (Phase E gate)

- Date: 2026-04-27
- Plan: `docs/dev/plans/pytest-subprocess-flakiness/plan.md`
- Task: `tasks/018-verify-xdist-3runs.md`
- Predecessor: `017-pytest-xdist-sanity-run.md` (sanity 通過: 28.7s, SIGSEGV 4)

## 実行構成

```bash
uv run pytest -n auto --dist=loadfile -p no:cacheprovider
```

- worker 数: auto (macOS / 12 cores → gw0..gw11)
- dist: `loadfile` (同一ファイルのテストは同一 worker)
- cache: 無効 (`-p no:cacheprovider`)
- 連続 3 ラン、各 run の生ログを `reports/xdist-run-{1,2,3}.log` に保存

## 3 ラン集計表

| Run | exit | passed | failed | errors | SIGSEGV (CalledProcessError) | Fatal segfault (faulthandler) | 所要時間 (real) | 備考 |
|-----|------|--------|--------|--------|------------------------------|-------------------------------|-----------------|------|
| 1   | 0    | 806    | 0      | 0      | 0                            | 48                            | 28.6s          | グリーン |
| 2   | 1    | 798    | 4      | 4      | 8                            | 55                            | 25.8s          | gw11 単発クラッシュで 8 件巻き添え |
| 3   | 0    | 806    | 0      | 0      | 0                            | 46                            | 26.4s          | グリーン |

### Run 2 の障害詳細

- すべて `[gw11]` で発生（同一 worker のクラッシュ）
- failed 4: `tests/test_tui_app_git_panel.py::*` 4 件
- errors 4: `tests/test_diff_view_e2e.py::*` 4 件
- 全 8 件のエラーメッセージは同一: `Command '['git', 'init', '-b', 'main']' died with <Signals.SIGSEGV: 11>`
- 単一 worker 上の Textual app 累積影響で git subprocess が SIGSEGV → 後続テストの setup を巻き込んだ典型パターン

## 決定論性評価

| 指標 | 値 |
|------|-----|
| SIGSEGV ばらつき幅 (max-min) | 8 (8 - 0) |
| 所要時間ばらつき幅 | 2.8s (28.6 - 25.8) |
| ラン全体グリーン率 | 2/3 |

- 所要時間は安定 (< 10% 揺らぎ)
- SIGSEGV は 0/8/0 のバイモーダル: 「全くないか、worker 1 つが死んで複数巻き添え」の二極化
- ばらつき幅 8 < 10 なので abort 基準（10 件以上）には抵触しない

## Abort 基準チェック

| 基準 | 結果 | 判定 |
|------|------|------|
| 所要時間 > baseline 165s + 30% (215s) | 全ラン < 30s | OK |
| SIGSEGV > baseline 23 | 最大 8 | OK |
| SIGSEGV ばらつき ≥ 10 | 8 | OK (但しギリギリ) |

→ **Abort には該当せず、判定継続**

## 3-tier 判定

| 条件 | 判定 |
|------|------|
| Tier 1: 3 ランすべて SIGSEGV 0 / failed 0 / errors 0 | **未達** (Run 2 で SIGSEGV 8, failed 4, errors 4) |
| Tier 2: 各 run の SIGSEGV ≤ 5 で retry 1 回でグリーン化可能 | **未達** (Run 2 が 8 件で上限 5 超過) |
| baseline より悪化 | **改善** (165s → 26-28s, SIGSEGV 23 → 0-8) |

### 結論: **Tier 1/2 未達**

ただし baseline 比では大幅改善:
- 所要時間: 165s → 約 27s (約 6 倍高速化)
- SIGSEGV (CalledProcessError): 23 → 0-8 (66-100% 改善)
- グリーン率: 0/3 → 2/3

**Tier 2 の閾値 (≤5) を 1 ラン中 1 回だけ超過 (8件)** という状態であり、Tier 2 にかなり近い。Run 2 の 8 件は同一 worker (gw11) の単発クラッシュに起因するため、retry 1 回でグリーン化は技術的には可能だが、plan のルール表に従い Tier 2 未達と判定する。

## 旧 baseline と新 xdist の比較

| 指標 | baseline (sequential) | xdist (3-run avg) | 改善率 |
|------|----------------------|-------------------|--------|
| 所要時間 | 165s | 27s | -83% |
| SIGSEGV (CalledProcessError) | 23 | 2.7 | -88% |
| failed | 多数 | 1.3 | 大幅改善 |
| errors | 19 | 1.3 | 大幅改善 |
| グリーン率 | 0/3 | 2/3 | 改善 |

xdist 化で全体的には大成功。残るは「単一 worker の累積影響でクラッシュする」局所問題。

## 次タスク

→ **019 へ分岐** (Tier 1/2 未達)

019 で扱うべき残課題（Run 2 から推察）:
- gw11 でクラッシュした原因は「同一 worker で複数の Textual app テストが累積した結果、git subprocess fork 時に SIGSEGV」と推定
- `--dist=loadfile` を `--dist=loadgroup` 等で worker 内テスト数をさらに細かく分散
- もしくは worker あたりの maxnumtests を制限 (`--maxprocesses` / per-worker test cap)
- もしくは Textual app teardown を強化（残存 fd / 残存 thread の片付け）して累積影響を抑える
- リトライ戦略 (`pytest-rerunfailures`) で Tier 2 に押し上げる選択肢も検討

## Files

- 生ログ: `reports/xdist-run-1.log`, `reports/xdist-run-2.log`, `reports/xdist-run-3.log`
- 本レポート: `reports/verify-xdist-2026-04-27.md`
