# Isolation Matrix: pytest 実行パターン別 SIGSEGV 発生状況

> 実行日: 2026-04-27
> 環境: macOS Darwin 25.3.0 / Python 3.12 / pytest
> 関連タスク: Plan pytest-subprocess-flakiness / Task 003

## 計測パターン

- **パターン 1 (single-file)**: 失敗が想定される 6 ファイルを 1 ファイルずつ単独実行
- **パターン 2 (six combined x3)**: 6 ファイルを合算して 1 回の pytest 起動で × 3 回繰り返し
- **パターン 3 (full suite x3)**: 全件フルラン × 3 回（タスク 002 のベースラインを再利用）

## サマリ表

| Pattern | Cmd | Passed | Failed | Errors | Deselected | SIGSEGV | Fatal | Exit | Time |
|---------|-----|-------:|-------:|-------:|-----------:|--------:|------:|-----:|-----:|
| 1-1: test_tui_app_git_panel.py 単独           | pytest <file> | 5  | 0 | 0 | 0 | 0 | 0 | 0 | 2.53s |
| 1-2: test_tui_app_e2e.py 単独                 | pytest <file> | 8  | 0 | 0 | 0 | 0 | 0 | 0 | 5.20s |
| 1-3: test_tui_app_perf.py 単独                | pytest <file> | 2  | 0 | 0 | 1 | 0 | 0 | 0 | 4.87s |
| 1-4: test_tui_app_tree_git_wiring.py 単独     | pytest <file> | 5  | 0 | 0 | 0 | 0 | 0 | 0 | 1.10s |
| 1-5: test_tui_tree_git_color.py 単独          | pytest <file> | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 3.99s |
| 1-6: test_vscode_like_file_view_e2e.py 単独   | pytest <file> | 7  | 0 | 0 | 0 | 0 | 0 | 0 | 1.88s |
| 2-1: 6 ファイル合算 run1                       | pytest 6files | 37 | 0 | 0 | 1 | 0 | 0 | 0 | 20.73s |
| 2-2: 6 ファイル合算 run2                       | pytest 6files | 37 | 0 | 0 | 1 | 0 | 0 | 0 | 19.84s |
| 2-3: 6 ファイル合算 run3                       | pytest 6files | 37 | 0 | 0 | 1 | 0 | 0 | 0 | 20.68s |
| 3-1: 全件 run1 (002 ベースライン)              | pytest        | 776 | 4 | 19 | 2 | 23 | 335 | 1 | 160.63s |
| 3-2: 全件 run2 (002 ベースライン)              | pytest        | 776 | 4 | 19 | 2 | 23 | 335 | 1 | 161.65s |
| 3-3: 全件 run3 (002 ベースライン)              | pytest        | 776 | 4 | 19 | 2 | 23 | 335 | 1 | 164.90s |

> 注: パターン 1 / 2 のログは `Fatal Python error` および `SIGSEGV` を含まない（`grep -lE "(Fatal|SIGSEGV|signal SIG|segmentation)"` でヒット 0）。
> ベースラインの「Fatal 335件」は Python ランタイムの fault handler が複数回トレースを吐いた結果であり、SIGSEGV 自体は 23 回発火している（worker death 数）。

## 集計サマリ

- パターン 1（6 ファイル単独）: **6 / 6 ファイルすべてで PASS**。SIGSEGV 0、Fatal 0。
- パターン 2（6 ファイル合算 × 3）: **3 / 3 回すべてで 37 passed**。SIGSEGV 0、Fatal 0。
- パターン 3（全件 × 3）: 776 passed, 4 failed, 19 errors, SIGSEGV 23 / Fatal 335 が完全一致で再現（決定論的）。

## 観察と仮説判定

### 観察 1: 単独ファイル実行ではいずれも全テスト成功

仮説 1（個別ファイル内の SIGSEGV 要因）および仮説 2（特定ファイルの実装が単独でも壊れる）は **棄却**。
6 つの「失敗ファイル」は単独実行ではすべて緑であり、ファイル単体に決定的バグはない。

### 観察 2: 6 ファイル合算でも全テスト成功

仮説「6 ファイル相互の依存（fixture, モジュールキャッシュ, グローバル状態）が原因」も **棄却に近い**。
6 ファイルだけを連続走らせる限り、3 回繰り返しても 1 度も SIGSEGV が出ない（合計 111 テスト）。

### 観察 3: 全件 (~800 テスト) でだけ決定論的に発火

問題は **「他のテストが先に大量に走った後の累積状態」によって発火する**。

考えられる累積要因:
- **FD / Mach port リーク**: macOS 固有の Mach port 上限超過 → libdispatch 内 SIGSEGV (仮説 5: PoC は Task 005)
- **objc fork-safety**: subprocess.run / Popen が後段で多発 → `OBJC_DISABLE_INITIALIZE_FORK_SAFETY` 関連 (仮説 4: PoC は Task 004)
- **Textual App 後始末漏れ**: prior な Textual app の event loop / writer thread が回収されず累積 (仮説 6: PoC は Task 006)
- **共通 fixture（git tmp repo）の累積**: ワーカープロセスでの累積生成 (Task 008)

### 仮説別の濃度（観察を踏まえた更新）

| 仮説 | 内容 | 単独 | 合算 | 全件 | 判定 |
|------|------|:---:|:---:|:---:|------|
| H1 | 個別ファイル単体に SIGSEGV を起こすコードがある | 0 | 0 | 23 | **棄却** |
| H2 | 6 ファイル間の相互依存（順序/fixture）で SIGSEGV | 0 | 0 | 23 | **棄却** |
| H3 | 全件累積（FD/Mach port/objc fork）で発火 | - | - | 23 | **濃厚** |
| H4 | objc fork-safety (subprocess 多発) | - | - | 23 | 濃厚 (Task 004 で検証) |
| H5 | FD / Mach port リーク | - | - | 23 | 濃厚 (Task 005 で検証) |
| H6 | Textual App teardown 漏れ | - | - | 23 | 並行候補 (Task 006 で検証) |

## 結論

- **仮説 H3〜H6 系の「累積要因」が真因濃厚**。問題のあるテスト 6 ファイル単体や合算では一切再現せず、全件フルランでのみ決定論的に出現する。
- 単一ファイル実行で全 6 ファイルが緑になることは、`pytest-forked` を「該当ファイルだけ」に適用すれば SIGSEGV を回避できる可能性が高いことを示唆する（タスク 010 の戦略を支持）。
- 次のタスク（004: objc fork-safety PoC, 005: FD/Mach port PoC, 006: Textual teardown PoC）の優先度は H3 系を絞り込む順で進めるのが妥当。Mach port や FD は macOS 固有の問題が出やすく、subprocess.run の呼び出し回数が多い `git_helpers` 系の累積影響を Task 005 / 008 で確認すべき。

## 計測ログ

- パターン 1: `reports/iso-single-{test_tui_app_git_panel,test_tui_app_e2e,test_tui_app_perf,test_tui_app_tree_git_wiring,test_tui_tree_git_color,test_vscode_like_file_view_e2e}.log`
- パターン 2: `reports/iso-six-run-{1,2,3}.log`
- パターン 3: `reports/baseline-run-{1,2,3}.log`（タスク 002 既存）

## 任意項目

- lsof による FD 監視は Task 005 (PoC FD/Mach port leak) で扱うため本タスクでは省略。
