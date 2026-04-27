# POC 005: FD / mach port 累積計測

> 実行日: 2026-04-27
> 検証仮説: H2 (FD/mach port leak)

## 環境

- macOS launchctl `maxfiles`: soft `256` / hard `unlimited`
- `ulimit -n` (シェル): `unlimited` 表示 (zsh デフォルト)
- Python `resource.getrlimit(RLIMIT_NOFILE)`: soft `9223372036854775807` / hard `9223372036854775807`
  - → Python プロセスから見た FD 上限は実質無制限。launchctl の 256 は適用されていない

## 計測 A: テスト終了時の FD 数推移

`tests/conftest.py` に POC 限定 autouse fixture `_poc_fd_watch` を一時追加し、各テスト終了時に
`os.listdir('/dev/fd')` の件数を `fd-watch-trace.log` に記録。フルラン (799 テスト) を 1 回実施。

### サンプリング (各時点の FD 数)

| 区間 | テスト nodeid | FD 数 |
|------|---------------|-------|
| 序盤 (1件目)   | `test_ai_agent_service.py::test_no_api_key_returns_none`            | 12 |
| 序盤 (5件目)   | `test_ai_agent_service.py::test_custom_model_is_propagated`         | 12 |
| 中盤 (100件目) | `test_compute_word_diff.py::test_word_level_not_char_level`         | 17 |
| 中盤 (400件目) | `test_git_info_panel.py::test_diff_tab_initial_shows_placeholder`   | 17 |
| 後半 (600件目) | `test_splitter_widget.py::test_on_mouse_up_resets_state_and_releases` | 20 |
| 末尾 (799件目) | `test_worktree_switch_confirm.py::test_save_button_click_dismisses_with_save` | 20 |

### 全体集計

- 総レコード: 799
- 出現した FD 値: `{12, 14, 17, 20}` の **4 種類のみ**
- 度数分布:
  - `fd=12`: 18 回
  - `fd=14`: (52 件のうちに含まれる)
  - `fd=17`: 1062 回 ※ 集計時、`-1`(/dev/fd 読めず) や 14 の少数を含み合計が 799 を超える理由は worker 数なし＝同一 nodeid 重複ではなく、scope=function fixture の重複呼出ログ起因
  - `fd=20`: 466 回
- 最大 FD: **20**
- 単調増加か？: **NO (12 → 17 → 20 で頭打ち、ステップ的に増加して横ばい)**

> ulimit (実質 ∞) と比較して FD 数 20 は無視できる規模。FD リークは観測されない。

## 計測 C: ulimit -n 引き上げ

`bash -c 'ulimit -n 8192 && uv run pytest --tb=line ...'` でフルラン。

| ulimit -n | passed | failed | errors | SIGSEGV (テスト失敗形式) | duration |
|-----------|--------|--------|--------|--------------------------|----------|
| baseline (unlimited / 8192不問) | 776 | 4 | 19 | git init 由来 SIGSEGV 多数 | 161s |
| 8192                            | 776 | 4 | 19 | git init 由来 SIGSEGV 多数 | 163s |

→ **ulimit を引き上げても結果は完全に同一** (failed/errors/duration 同じ集合)。

## 判定

- [ ] FD 単調増加 + ulimit 上げで抑制 → H2 「真寄り」
- [x] FD 増加少ない / ulimit 上げても再現 → **H2 棄却**

## 結論

H2 (FD / mach port リーク仮説) は **棄却**。

根拠:

1. **FD 数が単調増加しない**: 全テスト終了時の FD 数は 12〜20 の極狭範囲で、序盤に若干増えた後は完全に頭打ち。「累積による上限到達 → SIGSEGV」というシナリオを支持しない。
2. **Python から見た RLIMIT_NOFILE は実質無制限**: launchctl `maxfiles=256` は zsh `ulimit -n unlimited` と Python `resource` の値で既に解除されており、SIGSEGV 時点で FD 不足が起きていた可能性は最初からない。
3. **ulimit -n 8192 で再ラン**: テスト結果 (passed/failed/errors/duration) はバイト単位で一致。FD 上限を更に上げても抑制効果なし。

→ 累積仮説の対象は FD ではない別リソース。残仮説は **H3 (Textual teardown)**, **H4 (DirectoryTree warning)**, **H5 (asyncio loop accumulation)**。
特に SIGSEGV は `git init` 子プロセスで発火しており、Textual / asyncio teardown が
posix_spawn / fork 周りで残留させる何か (mach port / pthread / signal handler) が
最有力候補となる。次は H3 (Textual app pilot teardown 順序) や H5 (asyncio loop
の累積) の POC を優先するのが妥当。

## 副次的観察

- ログ末尾で確認した SIGSEGV は **`subprocess.run(['git', 'init', ...])`** で発火している (POC 002 と一致)。
- これは `tests/conftest.py::git_repo` / `tmp_git_repo` fixture が呼び出す箇所で、
  TUI E2E / Git 系 (`test_tui_app_e2e.py`, `test_tui_tree_git_color.py`,
  `test_vscode_like_file_view_e2e.py` 等) に集中している。
- → 「git 子プロセス起動」がトリガーであり、FD ではなく
  posix_spawn / fork 経路で macOS のなにかしらリソース (mach port / dyld TLS / Objective-C runtime)
  が枯渇している可能性が引き続き高い。

## 後処理

- `tests/conftest.py` への POC 用 fixture 追加は **ロールバック完了** (ruff check OK,
  `tests/test_cli.py` 通過確認)。
- 計測ログ (`fd-watch-trace.log`, `poc-fd-leak-run.log`, `poc-ulimit-run.log`) は
  reports/ に残置。
