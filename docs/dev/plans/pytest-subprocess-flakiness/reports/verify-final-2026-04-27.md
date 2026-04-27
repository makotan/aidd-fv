# Verify Report (Final) - 2026-04-27

## Plan: pytest-subprocess-flakiness

## DoD 達成可否

**NO** (DoD: フルランで SIGSEGV 0 件・全 pass を 3 回連続再現)

| 指標 | DoD | 実測 (post-revert) | ベースライン (002) |
|-----|-----|-------------------|-------------------|
| passed | 全件 (799) | 783 | 776 |
| failed | 0 | 4 | 4 |
| errors | 0 | 19 | 19 |
| SIGSEGV | 0 | 27 | 23 |

主要対処 (案 A: pytest-forked) が当環境 (macOS Apple Silicon + Python 3.12 + pytest-asyncio 1.x) で逆効果と判明し巻き戻し。副次的改善 (conftest 集約 + asyncio scope) で +7 passed の僅かな前進のみ。

## 全タスクの結果

| ID | タイトル | Status | 効果 |
|----|---------|--------|------|
| 001 | faulthandler 常時 ON | done | RCA 根拠取得 |
| 002 | ベースライン 3 ラン | done | 776/4/19 決定論的 |
| 003 | 切り分けマトリクス | done | 6 ファイル単独/合算で SIGSEGV 0、累積でのみ発火 |
| 004 | OBJC env PoC | done | 効果なし |
| 005 | FD/mach port PoC | done | 効果なし |
| 006 | Textual teardown PoC | done | 効果なし |
| 007 | pytest-forked 追加 | done | 依存追加のみ |
| 008 | conftest helpers | done | make_git_repo + fixture 集約 |
| 009 | 6 ファイル置換 | done | local helper → conftest API |
| 010 | pytestmark forked | reverted | **逆効果で撤回** |
| 011 | asyncio scope + doc | done | 効果は僅か (passed +7) |
| 012 | DoD 検証 (3 ラン) | done | NOT ACHIEVED |

## Root Cause Analysis

### 検証済み仮説 (棄却)

| 仮説 | 検証 | 結果 |
|-----|------|------|
| H1: macOS fork-after-thread (OBJC initialize) | PoC 004 | 棄却。OBJC env で効果なし |
| H2: FD/mach port leak | PoC 005 | 棄却。FD 数 20 で頭打ち、ulimit 無効 |
| H3: Textual teardown 不足 | PoC 006 | 棄却。`pilot.app.exit() + gc.collect()` 効果なし |
| H4: DirectoryTree.watch_path 未 await | PoC 006 | 棄却。強制 GC で警告も減らず |

### 残存する真因の候補

- **H5: asyncio loop / threading 累積** が最有力。ただし `asyncio_default_fixture_loop_scope=function` のみでは抑制効果僅少
- 観察: SIGSEGV のスタックトップは `concurrent/futures/thread.py:90 _worker` (ThreadPoolExecutor の worker thread)
- 800 テスト累積で thread / asyncio loop が積み上がり、subprocess.run の fork 経路と競合する可能性

## 採用対処と効果

| 対処 | 残置/撤回 | 効果 |
|-----|---------|------|
| 案 A: pytest-forked + pytestmark | **撤回 (010 reverted)** | 当環境 (macOS Apple Silicon) で `os.fork()` 自体が SIGSEGV → 逆効果 |
| 案 C: conftest fixture 集約 (008/009) | 残置 | subprocess 起動回数を削減、コード重複解消 |
| 案 D: OBJC env 常時設定 | **不採用 (PoC で効果なし)** | - |
| 案 E: Textual teardown 強化 | **不採用 (PoC で効果なし)** | - |
| 案 F: faulthandler 常時 ON | 残置 | 今後の RCA 根拠 |
| 追加: asyncio_default_fixture_loop_scope | 残置 | 効果僅少だが副作用なし |

## 残課題

1. **当環境での pytest-forked 不適合**: `os.fork()` 段階で fork-after-thread が発火。Linux runner なら異なる可能性あり (未検証)
2. **代替案候補**:
   - pytest-xdist (`-n N --dist=loadfile`): プロセス分離をワーカー単位で行うため fork タイミングが異なる
   - `pytest-isolate` (subprocess ベース): pytest-forked と異なり subprocess 経由
   - 6 ファイル群を別実行スクリプトで個別起動 (`for f in ...; do uv run pytest $f; done`): 確実だが CI 効率は悪化
   - Textual / pytest-asyncio バージョンアップ: 未試行
3. **Textual バージョン判断**: 仮説 H5 が真であれば、Textual の event loop 管理改善 (上位バージョン) で解消される可能性。POC 価値あり
4. **CI 整備時の参照**: タスク 014 で `docs/dev/notes/ci-pytest-considerations.md` にメモ化

## 関連ファイル

- Plan: [`plan.md`](../plan.md)
- ベースライン: [`baseline-2026-04-27.md`](baseline-2026-04-27.md)
- 切り分け: [`isolation-matrix-2026-04-27.md`](isolation-matrix-2026-04-27.md)
- PoC レポート: [`poc-objc-2026-04-27.md`](poc-objc-2026-04-27.md), [`poc-fd-leak-2026-04-27.md`](poc-fd-leak-2026-04-27.md), [`poc-app-teardown-2026-04-27.md`](poc-app-teardown-2026-04-27.md)
- DoD 検証: [`final-2026-04-27.md`](final-2026-04-27.md), `final-run-{1,2,3}.log`
- リバート後検証: `post-revert-fullrun.log`
- Phase A+B verify: [`verify-2026-04-27.md`](verify-2026-04-27.md)
- CI 整備メモ (014): [`ci-pytest-considerations.md`](../../notes/ci-pytest-considerations.md)

## 次のアクション (Plan 完了後)

- 当 Plan は DoD 未達で完了。次 Plan で `pytest-xdist` または Textual バージョンアップを検証する
- conftest 集約 (008/009) と faulthandler (001) と asyncio scope (011) は残置で開発継続
