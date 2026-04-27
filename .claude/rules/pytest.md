---
paths:
  - "tests/**/*.py"
  - "**/conftest.py"
  - "pyproject.toml"
  - "docs/dev/notes/pytest-xdist-policy.md"
  - "docs/dev/notes/pytest-forked-policy.md"
  - "docs/dev/notes/pytest-xdist-considerations.md"
  - "docs/dev/notes/ci-pytest-considerations.md"
---

# pytest 運用ルール (Tier 1 構成)

`tests/`、`conftest.py`、`pyproject.toml` を編集する作業 / pytest を実行する作業では、以下を必ず守る。詳細・経緯・履歴は `@../../docs/dev/notes/pytest-xdist-policy.md` を参照。

## 推奨実行コマンド (運用デフォルト)

```bash
uv run pytest -n auto --dist=loadgroup \
  --reruns 1 --only-rerun "Signals.SIGSEGV" \
  -p no:cacheprovider
```

- `-n auto`: 12 worker 並列 (macOS 12 cores 想定)
- `--dist=loadgroup`: `xdist_group` マーカーで手動分散。**`--dist=loadfile` には戻さない** (gw11 累積で SIGSEGV 8 件再発するリスク)
- `--reruns 1 --only-rerun "Signals.SIGSEGV"`: 確率的 SIGSEGV を 1 回だけ retry
- `-p no:cacheprovider`: `.pytest_cache/` 競合書き込み回避
- **`addopts` には書かない**。コマンドラインで毎回明示する方針

rerun 不要な軽量実行は最小構成 `uv run pytest -n auto --dist=loadgroup -p no:cacheprovider` でも可。

## 期待値 (Tier 1 / 2026-04-27 実測)

| 指標 | 目安 |
|------|------|
| 所要時間 | 約 29〜31s |
| passed | 806 (full collect、coverage モード除く) |
| SIGSEGV | 0 件 |
| RERUN | 0〜3 件で正常 / 4〜9 で要注意 / 10 以上で異常 |

## 新規 Textual 系テストファイルの追加ルール

`Pilot` を使う Textual 系テストファイルを追加する場合は、ファイル先頭で必ず `xdist_group` を宣言する。group は既存マッピング (下記) のどれかに割り当てる。一般のテスト (Pilot 不使用) は無宣言で OK。

```python
import pytest
pytestmark = pytest.mark.xdist_group("textual_tui_app_X")
```

| group | 担当範囲 |
|-------|----------|
| `textual_tui_app_a` | `test_tui_app_e2e.py` |
| `textual_tui_app_b` | `test_tui_app_perf.py` |
| `textual_tui_app_c` | `test_tui_app_git_panel.py` |
| `textual_tui_app_d` | `test_tui_app_tree*.py`, `test_tui_tree_git_color.py` |
| `textual_tui_app_e` | `test_tui_app_layout.py`, `pane_persistence`, `pane_size`, `toggle`, `toggle_e2e` |
| `textual_pilot_f` | `test_diff_view_e2e.py`, `test_help_screen_e2e.py`, `test_vscode_like_file_view_e2e.py` |
| `textual_tui_app_g` | `test_tui_app_editor.py`, `test_tui_app_help.py`, `test_tui_app_replace_ai_agent.py`, `test_tui_app_worktree_switch.py` |
| `textual_tui_app_h` | `test_tui_app_worktree_switch_e2e.py` |

## subprocess の使い方

テスト本体から `subprocess.run(["git", ...])` を **直接呼ばない**。`tests/conftest.py` の以下のヘルパを使う。

| ヘルパ | 用途 |
|--------|------|
| `make_git_repo(path, files=..., initial_commit=True, branch="main")` | git 初期化 + 任意の初回コミット |
| `commit_files(repo, files, message="update")` | 既存 repo への追加コミット |
| `add_worktree(repo, branch, worktree_path)` | `git worktree add` |
| `run_git(repo, *args)` | 上記で表現できない git 操作の薄いラッパ |

`monkeypatch` / `patch` で `subprocess.run` を mock するのは OK (現行通り)。

## SIGSEGV 検知抜け漏れ (必須 3 点)

検証スクリプトを書く / pytest 結果を集計する場合、**必ず以下を満たす**。詳細・参考項目・コピペ可能なテンプレは `@../../docs/dev/notes/pytest-xdist-policy.md` の「SIGSEGV 検知抜け漏れチェックリスト」セクションを参照。

### 1. exit code を `tee` で取りこぼさない

`pytest ... | tee log` のように `tee` を経由するとシェルの `$?` が tee の exit code (常に 0 近く) になり、pytest の失敗を見逃す。**`set -o pipefail`** をスクリプト先頭に置くか **`${PIPESTATUS[0]}`** を明示確認する。

```bash
set -o pipefail
uv run pytest -n auto --dist=loadgroup -p no:cacheprovider | tee "$LOG"
EXIT_CODE=${PIPESTATUS[0]}
test "$EXIT_CODE" -eq 0 || { echo "pytest failed: $EXIT_CODE"; exit "$EXIT_CODE"; }
```

### 2. xdist worker プロセスごとクラッシュも集計する

worker 全滅 (`replacing crashed worker gwN`) は `Signals.SIGSEGV` 文字列に出ず、rerunfailures も発火しない。SIGSEGV grep に **必ず併用集計**する。

```bash
grep -cE "crashed|node down|worker.*disappeared" "$LOG"
```

### 3. SIGABRT / SIGBUS / SIGILL の混入も拾う

`--only-rerun "Signals.SIGSEGV"` のみだと SIGABRT (`os.abort`) / SIGBUS (mmap 不整合) / SIGILL (不正命令) が retry 対象から漏れる。**集計側は 4 シグナル並列**で数える。

```bash
grep -cE "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)" "$LOG"
```

CI 拡張時は rerun も `--only-rerun "Signals\.(SIGSEGV|SIGABRT|SIGBUS|SIGILL)"` に広げる。

### 4. passed の絶対値を baseline と突き合わせる

「SIGSEGV 0」だけ確認すると collection エラーで 100 件丸ごと落ちていても気づかない。**`passed` の数を baseline (現時点 806) と必ず突き合わせる**。

```bash
grep -oE "[0-9]+ passed" "$LOG" | tail -n 1
```

## やってはいけないこと

- `--dist=loadfile` への切り戻し (gw11 累積で Tier 3 リグレッション)
- `pyproject.toml` の `addopts` に `-n auto` / `--dist` / `--reruns` を追記する (毎回明示の方針を破る)
- `pytest-forked` の導入 (macOS Apple Silicon で逆効果。詳細: `@../../docs/dev/notes/pytest-forked-policy.md`)
- `subprocess.run(["git", ...])` のテスト本体での直呼び (上記 fixture を使う)
- `tee` 経由でログを取りつつ `set -o pipefail` も `${PIPESTATUS[0]}` も使わない検証スクリプト

## 参照

- 詳細リファレンス (履歴・期待値・テンプレ): `@../../docs/dev/notes/pytest-xdist-policy.md`
- forked / fork 関連の制約: `@../../docs/dev/notes/pytest-forked-policy.md`
- CI 整備時の旧メモ: `@../../docs/dev/notes/ci-pytest-considerations.md`
