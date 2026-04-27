# Plan: pytest-subprocess-flakiness

> **Revision 2 (2026-04-27)** — 旧版で採用した案A (pytest-forked) は本環境で逆効果と判明し撤回済み。
> 本改訂版は **案G `pytest-xdist`** で SIGSEGV 累積回避を試行する方針に差し替える。
> 旧版データはすべて保全し、判断根拠は [`reports/findings-2026-04-27.md`](reports/findings-2026-04-27.md) に集約する。
>
> **2026-04-27 完了 (Tier 3)** — Phase E 全タスク (015〜021) を消化し、**Tier 3 (known limitation として記録)** で Plan クローズ。
> xdist 採用で baseline 比 約 6 倍高速化 (165s → 約 27s) + SIGSEGV 88% 削減 (23 → 平均 2.7) を達成したが、3 ラン全グリーンには未到達。
> 採用構成: `pytest-xdist>=3.6` を dev 依存に追加 (3.8.0 install)。`addopts` は変更せず、運用ガイド [`../../notes/pytest-xdist-policy.md`](../../notes/pytest-xdist-policy.md) でコマンドラインに `-n auto --dist=loadfile -p no:cacheprovider` を毎回明示する方針。
> Tier 3 判定の根拠: 019 で textual 8.2.4 / pytest-asyncio 1.3.0 が制約上 patch 最新だったため upgrade 余地なし、018 worst case (SIGSEGV 8) からの差分も「5 件以上減少」基準に未達。020 は Decision Gate に従い **スキップ**。

## Requirements Summary

`uv run pytest` のフルラン時に subprocess.run が **SIGSEGV: 11** で死ぬ flakiness の **恒久対処** を引き続き探す。
旧版 (Phase A〜D) で「単独/6合算では 0 件、フルランでのみ 23 件決定論的に発火」「pytest-forked は逆効果」「OBJC env / Textual teardown は効果なし」が確定。
SIGSEGV のスタックトップは `concurrent/futures/thread.py:90 _worker` で、**asyncio loop / threading 累積 (H5)** が最有力残存仮説。

本改訂版では **テストを複数 worker プロセスに分散させて累積を断ち切る** アプローチ (`pytest-xdist`) を主軸に検証する。

- 直近実績 (post-revert): 783 passed / 4 failed / 19 errors / SIGSEGV 27
- ベースライン: 776 passed / 4 failed / 19 errors / SIGSEGV 23
- 影響テスト: `test_tui_app_git_panel.py`, `test_tui_app_e2e.py`, `test_tui_app_perf.py`, `test_tui_app_tree_git_wiring.py`, `test_tui_tree_git_color.py`, `test_vscode_like_file_view_e2e.py`
- 環境: macOS Darwin 25.3.0 (Apple Silicon) / Python 3.12.13 / Textual 8.x / pytest-asyncio 1.3.0

### Goal / DoD（3-tier化）

旧版は Tier 1 一択でエスケープ経路がなかったため、撤退条件を事前合意する形に再交渉する。

| Tier | 条件 | 判断 |
|------|------|------|
| **Tier 1 (理想)** | フルラン SIGSEGV 0 件 × 3 連続 | 完全達成として Plan クローズ |
| **Tier 2 (許容)** | SIGSEGV ≤ 5 件 / retry 1 回でグリーン化可能 | 暫定運用として残置、CI 検討時に retry 戦略を組み込む |
| **Tier 3 (撤退)** | 案G + 案H でも改善なし | known limitation として `docs/dev/notes/pytest-xdist-policy.md` に運用回避策を記録、CI では該当 6 ファイルを別ジョブに分離 |

旧版 DoD「SIGSEGV 0 件 × 3」は Tier 1 として継承。Tier 2/3 は今回新設。

### スコープ外

- 新規プロダクション機能追加
- CI ワークフロー本体の整備（メモのみ。後続 Plan へ）
- Textual / pytest-asyncio の major バージョン変更（patch アップデートは Tier 2 未達時の保険として 019 で検討）

## Design Overview

### 採用方針（旧版から差し替え）

| 案 | 名称 | 採用判断 | 備考 |
|----|------|----------|------|
| 案A | pytest-forked + pytestmark.forked | **撤回済み (010 reverted)** | macOS Apple Silicon で `os.fork()` 自体が SIGSEGV → 5 倍悪化 |
| 案C | conftest fixture 集約 (`make_git_repo`) | **採用済み・残置** | flakiness とは独立した品質改善 |
| 案D | OBJC env (`OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES`) | **不採用 (PoC 004 で効果なし)** | - |
| 案E | Textual app teardown 強化 | **不採用 (PoC 006 で効果なし)** | - |
| 案F | faulthandler 常時 ON | **採用済み・残置** | RCA 根拠取得に有効 |
| 案G | **pytest-xdist `-n auto --dist=loadfile`** | **本改訂で主軸採用** | worker プロセス分離で累積を断ち切る。fork タイミングが pytest-forked と異なる |
| 案H | Textual / pytest-asyncio patch upgrade POC | **保険 (017 未達時のみ)** | H5 が真であれば event loop 管理改善で解消の可能性 |
| asyncio_default_fixture_loop_scope | **採用済み・残置** | 効果僅少だが副作用なし |

### 仮説（再整理）

旧版から H1〜H4 (棄却済み) を削除し、現在生きている仮説のみ残す:

- 🟢 **H4 (補強)**: fork-after-thread が原因。案A の悪化結果で逆向きに H4 が補強された (fork ポイントを増やすと悪化 = fork が悪さの本体)
- 🟡 **H5**: asyncio loop / threading 累積。`concurrent/futures/thread.py:90 _worker` のスタックトップから示唆。pytest-xdist で worker プロセス境界を入れれば回避できる可能性

### Interfaces (信号機付き)

```toml
# pyproject.toml
# [dependency-groups.dev] += ["pytest-xdist>=3.6"]
# [tool.pytest.ini_options]
#   addopts += "-n auto --dist=loadfile"   # 🟡 fileごとにworker割当 = 同一ファイルは同一プロセス
```

```bash
# 推奨実行コマンド (Tier 1 検証)
uv run pytest -n auto --dist=loadfile           # 🟡 file単位分散
uv run pytest -n 4 --dist=loadgroup             # 🔴 group hint 必要時のフォールバック
```

> **`--dist=loadfile` を選ぶ理由**: 単一ファイル内のテストは同じ worker で動くので、ファイル内で構築した fixture 状態を壊さない。ファイル境界で worker が変われば、800 件の thread/loop 累積が分散される。

## Task Dependency Graph

旧版 014 の後ろに 015〜021 を追加。017 を Tier 1 達成判定の **gate** にする。

```
[既存 (旧版完了)]
  Phase A: 001 → 002 → 003
  Phase B: 004, 005, 006
  Phase C: 007 → 008 → 009 → 010(reverted) → 011
  Phase D: 012 → 013 → 014

[本改訂版 Phase E (pytest-xdist)]
  015 (findings index)
   └▶ 016 (xdist 依存追加)
        └▶ 017 (xdist 軽量 verify: 1 run + 短時間 sanity)
             └▶ 018 (xdist フルラン × 3 = Tier 1/2 判定 gate)
                  ├─(Tier 1/2 達成)─▶ 020 (最終 verify × 3)
                  └─(未達)──────────▶ 019 (Textual/pytest-asyncio upgrade POC)
                                       └▶ 020 (最終 verify × 3)
                                            └▶ 021 (RCA + policy 更新)
```

### Phase 概要

| Phase | 目的 | タスク | 状態 |
|-------|------|--------|------|
| A | 再現環境確立・crash log 取得 | 001-003 | ✅ done |
| B | 仮説検証 POC | 004-006 | ✅ done (全棄却) |
| C | 案A+C 適用（依存追加・fixture 集約・marker 付与） | 007-011 | ⚠️ 010 reverted、他は done |
| D | 旧 DoD 検証・記録 | 012-014 | ✅ done (DoD 未達でクローズ) |
| **E** | **pytest-xdist 検証 (本改訂版)** | **015-021** | ✅ done (Tier 3) — 020 は Decision Gate でスキップ |

## Guardrails (今回新設)

旧版で「dev-run が 5 倍悪化に気づかず突き進んだ」のが事故の本質。再発防止のため各タスクに以下を強制する:

### 1. Abort criteria (各タスク必須記載)

```markdown
## Abort criteria
- フルラン所要時間が baseline (165s) + 30% (≈ 215s) を超えたら次タスクに進まない
- SIGSEGV 件数が baseline (23) を超えたら即時リバート
- failed + errors の合計が baseline (4 + 19 = 23) を超えたら一時停止して原因調査
```

### 2. Verify gate を必須化

旧版で 010 (適用) が 012 (verify) より先に done 扱いされたのが事故の発端。本改訂では **適用タスクの直後に必ず軽量 verify (最低 1 run) を挟む**。

- 016 (適用) → **017 (軽量 verify, 1 run)** → 018 (フルラン × 3) という二段構え
- 017 が abort criteria に抵触したら 018 には進まず 019 へ分岐

### 3. 分岐 gate の明示

018 を **Tier 1/2 判定 gate** とする。dev-run が暴走して 019 まで突き進まないよう、タスク本文に gate 条件を明記する。

## Cross-Plan Dependencies

- 旧版で残置した conftest 集約 (`tests/conftest.py` の `make_git_repo` 等) は本改訂版でもそのまま使う
- 並行する開発 PR と subprocess 系テストが衝突する可能性は引き続きあり
- pytest-xdist 導入後はテスト間の状態共有 (グローバル変数 / モジュールレベル状態) が顕在化しやすいため、016〜017 で `--collect-only` と短時間 sanity 検証を必須化

## Cross-cutting Followups (横展開チケット候補)

Phase E 完了 (Tier 3) 時点で 1〜2 個に絞り込んだ候補は、後続 Plan [test-flakiness-mitigations](../test-flakiness-mitigations/plan.md) (2026-04-27 / Tier 1 でクローズ) で **すべて消化済み**:

- [x] **TUI 統合テストのコーディング規約整備** (最優先): test-flakiness-mitigations Task 001 で 8 テストファイルの `subprocess.run` 直呼びを `conftest.make_git_repo` / `commit_files` / `add_worktree` fixture に集約済み
- [x] **`pytest-rerunfailures` POC**: test-flakiness-mitigations Task 003 で `pytest-rerunfailures>=14` (実測 16.1) を dev 依存に追加し、`--reruns 1 --only-rerun "Signals.SIGSEGV"` 構成で正式運用化 (rerun は保険として動作、Tier 1 構成では発火 0)

> 既存候補のうち **CI 6 ファイル分離ジョブ** は xdist で十分高速化された (165s → 約 27s) ため優先度低と判断、横展開チケットからは除外。**pytest-asyncio loop scope = session 検証** は H5 仮説の追検証に該当するが、test-flakiness-mitigations Phase A で Tier 1 達成 (SIGSEGV 0 × 3 連続) のため Phase B PoC (asyncio session scope / subprocess warm-up) は不要となりスキップ。
>
> **「Textual 8→9 minor upgrade Plan」も Tier 1 達成のため不要** となった (旧 Plan で Tier 2/3 着地時の保険として残されていた候補)。Tier 1 が再度悪化した場合のみ復活候補とする。

## Open Questions

Phase E 完了に伴いすべてクローズ:

- ~~017 の軽量 verify 結果次第で 018 のフルラン回数を 3 → 5 に増やすか~~ → **クローズ** (017 が abort 基準クリアのため 018 は 3 ラン実施で確定)
- ~~pytest-xdist の `--dist=loadfile` で worker 全滅時に `--dist=loadgroup` 切り替え判断~~ → **クローズ** (worker 全滅は発生せず、`loadfile` のまま採用。`loadgroup` は運用負荷の観点で不採用)
- ~~Tier 2 達成時の retry プラグイン採用是非~~ → **クローズ** (Tier 2/Tier 3 のいずれも未達 → Tier 3。retry プラグインは Cross-cutting Followup へ移管)

## 関連リソース

- 学びインデックス: [`reports/findings-2026-04-27.md`](reports/findings-2026-04-27.md) (015 で生成、021 で Phase E 結果追記)
- 旧版 verify レポート: [`reports/verify-final-2026-04-27.md`](reports/verify-final-2026-04-27.md)
- Phase E xdist verify: [`reports/verify-xdist-2026-04-27.md`](reports/verify-xdist-2026-04-27.md) (018), [`reports/upgrade-poc-2026-04-27.md`](reports/upgrade-poc-2026-04-27.md) (019)
- ベースライン: [`reports/baseline-2026-04-27.md`](reports/baseline-2026-04-27.md)
- CI 整備メモ (014): [`../../notes/ci-pytest-considerations.md`](../../notes/ci-pytest-considerations.md)
- xdist 運用ポリシー (021 / Tier 1 化済み): [`../../notes/pytest-xdist-policy.md`](../../notes/pytest-xdist-policy.md)
- 後続 Plan (Tier 1 達成): [`../test-flakiness-mitigations/plan.md`](../test-flakiness-mitigations/plan.md)
- 後続 Plan の最終 RCA: [`../test-flakiness-mitigations/reports/rca-final-2026-04-27.md`](../test-flakiness-mitigations/reports/rca-final-2026-04-27.md)
