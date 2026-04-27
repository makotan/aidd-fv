# Plan: test-flakiness-mitigations

> **2026-04-27 Plan クローズ** — Tier 1 達成 (SIGSEGV 0 × 3 ラン)。タスク 001〜004 を実施、Tier 1 達成のため 005/006 PoC はスキップ。詳細は [reports/rca-final-2026-04-27.md](reports/rca-final-2026-04-27.md) を参照。
>
> **2026-04-27 起票** — 先行 Plan [`pytest-subprocess-flakiness`](../pytest-subprocess-flakiness/plan.md) が Tier 3 (known limitation) でクローズした残存 SIGSEGV (フルランで平均 2.7 件) のさらなる削減を狙う。
> 旧 Plan の Cross-cutting Followups「TUI 統合テストのコーディング規約整備」「pytest-rerunfailures POC」を本 Plan で具体化する。

## Requirements Summary

`uv run pytest -n auto --dist=loadfile -p no:cacheprovider` で残存している **確率的 SIGSEGV (3 ラン中 1 ラン程度発生 / 主に gw11 worker 累積)** を、運用上ほぼ気にならないレベル (Tier 1 = 0 件 × 3 ラン) まで下げる。

短期 (🟢) で効果が期待できる 3 案を主軸とし、中期 (🟡) の PoC 2 件を Tier 1 未達時の保険として組み込む。Textual minor upgrade (8→9) は別 Plan で評価するためスコープ外。

### 入力（このPlanに渡された改善案リスト）

🟢 **短期 (本Planのスコープ)**

1. subprocess 直呼び禁止リファクタ ─ `tests/conftest.py::make_git_repo` fixture へ統一
2. `xdist_group` マーカーで Textual 系テストを分散 ─ `--dist=loadgroup` + `@pytest.mark.xdist_group("textual_heavy")` で gw11 累積を防ぐ
3. `pytest-rerunfailures` 導入 ─ `--reruns 1 --only-rerun "Signals.SIGSEGV"` で確率的 SIGSEGV を 1 回リトライで吸収

🟡 **中期 (本Planのスコープ・PoC ゲート付き)**

4. `pytest-asyncio` の `asyncio_default_fixture_loop_scope = "session"` 化 PoC
5. ~~Textual 8 → 9 minor upgrade~~ ─ **本Planではスコープ外**。別 Plan として切り出し
6. subprocess 事前 warm-up fixture ─ session-scoped で `git --version` を最初に 1 回実行し fork-after-thread タイミングを制御

### Goal / DoD（3-tier 化、旧 Plan を継承）

| Tier | 条件 | 判断 |
|------|------|------|
| **Tier 1 (理想)** | フルラン SIGSEGV 0 件 × 3 連続ラン | 完全達成として Plan クローズ |
| **Tier 2 (許容)** | SIGSEGV ≤ 1 件 / リトライで全グリーン化 | 暫定運用として残置、運用ノートに記録 |
| **Tier 3 (撤退)** | 短期+中期すべて適用しても旧 baseline (平均 2.7) を有意に下回らない | known limitation として `docs/dev/notes/pytest-xdist-policy.md` に追記し、CI で 6 ファイル分離ジョブを再検討 |

「有意に下回る」の定義: 3 ラン平均 SIGSEGV が 1.0 件以下、かつ最悪値 2 件以下。

### スコープ外

- 新規プロダクション機能追加
- Textual 8 → 9 minor upgrade（別 Plan で評価）
- Textual / pytest-asyncio の major バージョン変更
- CI ワークフロー本体の整備
- xdist 採用の是非自体の再評価（旧 Plan で確定済み）

## Design Overview

### 採用方針サマリ

| 案 | 名称 | フェーズ | 採用判断 |
|----|------|---------|---------|
| 1 | subprocess 直呼び禁止 + fixture 集約 | A | 🔵 採用（最重要） |
| 2 | xdist_group マーカー導入 | A | 🟡 採用（loadfile→loadgroup 切替を含む） |
| 3 | pytest-rerunfailures 導入 | A | 🟡 採用（実質 Tier 2 運用化） |
| 4 | asyncio loop scope = session | B (PoC) | 🟡 Tier 1 未達時の保険 |
| 6 | subprocess warm-up fixture | B (PoC) | 🟡 Tier 1 未達時の保険 |

### 仮説

旧 Plan の H4/H5 を継承:

- 🟢 **H4 補強**: fork-after-thread が原因。Textual の Pilot や asyncio worker thread が起動した後で subprocess.run が fork すると稀に SIGSEGV
- 🟡 **H5**: asyncio loop / threading 累積。worker プロセス境界 (xdist) でリセットしても、worker 内のテスト数が多いファイルで再累積する → `xdist_group` でファイルをまたぐ分散を許す or session scope で 1 つの loop に集約することで対処したい

### Interfaces (信号機付き)

```toml
# pyproject.toml: dev 依存追加
# [dependency-groups.dev] += [
#   "pytest-rerunfailures>=14",   # 🔵 公式・成熟
# ]

# [tool.pytest.ini_options]
#   markers += [
#     "xdist_group: 同一 group のテストを同一 worker に固定する手動分散ヒント (loadgroup)",
#   ]
#   # asyncio_default_fixture_loop_scope は task 004 で session 化を PoC
```

```bash
# 推奨実行コマンド
uv run pytest -n auto --dist=loadgroup --reruns 1 --only-rerun "Signals.SIGSEGV" -p no:cacheprovider   # 🟡 task 002+003 完了後
```

```python
# テストファイル先頭への group 付与例
# tests/test_tui_app_e2e.py
import pytest
pytestmark = pytest.mark.xdist_group("textual_heavy_a")  # 🟡 file 単位で group を割り当て
```

```python
# tests/conftest.py: warm-up fixture (task 005)
@pytest.fixture(scope="session", autouse=True)
def _subprocess_warmup() -> None:  # 🔴 PoC: 効果未検証
    """fork-after-thread 仮説を回避するため、worker 起動直後の thread 未生成状態で subprocess を 1 度回す。"""
    import subprocess
    subprocess.run(["git", "--version"], capture_output=True, check=False)
```

## Task Dependency Graph

短期 (Phase A) を直列に消化したのち、Tier 1 達成可否で Phase B (PoC) を実施する。

```
[Phase A: 短期施策]
  001 (subprocess 棚卸し + 移行)
   └▶ 002 (xdist_group マーカー導入 + loadgroup 切替)
        └▶ 003 (pytest-rerunfailures 導入)
             └▶ 004 (フルラン × 3 検証 = Tier 1/2 判定 gate)
                  ├─(Tier 1 達成)─▶ 007 (RCA + policy 更新 + クローズ)
                  └─(未達)──────────▶ Phase B
                                        ├▶ 005 (asyncio loop scope = session PoC)
                                        └▶ 006 (subprocess warm-up fixture PoC)
                                             └▶ 004 を再実行
```

### Phase 概要

| Phase | 目的 | タスク | 状態 |
|-------|------|--------|------|
| A | 短期 3 案の適用 + 検証 gate | 001 → 002 → 003 → 004 | 🟡 pending |
| B | 中期 PoC (Tier 1 未達時のみ) | 005, 006 | ⏸ blocked by 004 結果 |
| 仕上げ | RCA + policy 更新 + クローズ | 007 | 🟡 pending |

## Guardrails (旧 Plan を継承)

各タスク必須記載:

```markdown
## Abort criteria
- フルラン所要時間が baseline (xdist で 約 27s) + 50% (≈ 41s) を超えたら次タスクに進まない
- SIGSEGV 件数が baseline (平均 2.7 / 最悪 8) を超えたら即時リバート
- failed + errors の合計が baseline を超えたら一時停止して原因調査
```

### Verify gate を必須化

旧 Plan の事故再発防止のため、**適用タスクの直後には必ず軽量 verify (1 ラン) を含める**。004 はそれを束ねるフルラン × 3 ラン gate。

### 分岐 gate の明示

004 を **Tier 1 判定 gate** とする。Tier 1 達成なら 005/006 は実施せず 007 へ直行。Tier 2 のみ達成は許容して 005/006 の実施可否をユーザーに問う。

## Cross-Plan Dependencies

- 旧 Plan [`pytest-subprocess-flakiness`](../pytest-subprocess-flakiness/plan.md) の `tests/conftest.py::make_git_repo` を活用する（破壊的変更不可）
- 旧 Plan の `notes/pytest-xdist-policy.md` を 002 の `--dist=loadgroup` 切替で更新する
- 別 Plan 候補「Textual 8→9 minor upgrade」は本 Plan のスコープ外。Tier 1 未達時の追加保険として参照する

## Cross-cutting Followups

- [ ] **Textual 8 → 9 minor upgrade Plan**: 本 Plan が Tier 2 / Tier 3 で着地した場合に切り出す（Phase E の 019 で患者上げ余地なしと判定済みのため major/minor 上げが必要）
- [ ] **CI 6 ファイル分離ジョブ**: Tier 3 着地時のみ復活させる候補

## Open Questions

- 002 で `--dist=loadgroup` に切り替えた場合、group 未指定のテストはデフォルトで分散されるか？ → pytest-xdist ドキュメント確認は task 002 内で実施
- 003 の `--reruns 1` で SIGSEGV をリトライ吸収できるか（プロセスごと死んでいる場合に xdist が再投入できるか） → task 003 で要 PoC

## 関連リソース

- 旧 Plan: [`../pytest-subprocess-flakiness/plan.md`](../pytest-subprocess-flakiness/plan.md)
- 旧 xdist 運用ポリシー: [`../../notes/pytest-xdist-policy.md`](../../notes/pytest-xdist-policy.md)
- 旧 Phase E verify レポート: [`../pytest-subprocess-flakiness/reports/verify-xdist-2026-04-27.md`](../pytest-subprocess-flakiness/reports/verify-xdist-2026-04-27.md)
- 本 Plan reports/: 各タスクの verify ログ出力先
