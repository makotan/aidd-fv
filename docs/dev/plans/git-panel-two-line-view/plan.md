# Plan: git-panel-two-line-view

> 元 PRD: `.dcs/20260427063318_git_panel_two_line_view/prd.md`（388 行・全文 Read 済）
> モード: Lightweight（PRD §6.1 にタスク分解、§5 に詳細設計が既に記載済）
> 作成日: 2026-04-27

## Requirements Summary

`GitInfoPanel`（TUI 右上）の更新ファイル一覧 (`#git-list` OptionList) のラベル表示を、現状の 1 行
`{symbol}  {rel_path}` から、VSCode Source Control パネル風の 2 行レイアウトへ変更する:

- **1 行目**: `{colored_symbol} {filename}`（`filename = PurePosixPath(rel_path).name`、symbol は
  ステータス別の色・bold）
- **2 行目**: `   {parent_dir}`（3 スペースインデント、POSIX 形式の親ディレクトリ、dim スタイル）
- **ルート直下フォールバック**: `parent == PurePosixPath(".")` のとき 2 行目を出力せず、1 行のまま

ステータス記号の配色は `tui_app.tcss` の `directory-tree--git-*`（`tui_app.tcss:78-83`）と同じ
HEX に揃え、ツリー側との「色 = 状態」マッピングを統一する。`conflict` のみ bold。

外部 API（`GitInfoPanel.refresh_status()`、`GitInfoPanel.FileChosen` Message、`option.id == str(abs_path)`
規約）はすべて不変で、本変更はラベル組み立てのみのリファクタである。

詳細な機能要件・受け入れ基準・リスクは元 PRD を参照
（`.dcs/20260427063318_git_panel_two_line_view/prd.md`）。

## Design Overview

### インターフェースファースト設計（信号機付き）

#### services/git_info.py に追加

```python
# 🔵 PRD §5.2 — ステータス記号の色 + bold フラグ。
# tui_app.tcss:78-83 の `directory-tree--git-*` と同じ HEX を採用し、
# ツリー側との視覚整合を保つ。
STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]] = {
    "modified":  ("#F9E2AF", False),
    "staged":    ("#89B4FA", False),
    "deleted":   ("#F38BA8", False),
    "renamed":   ("#CBA6F7", False),
    "untracked": ("#A6E3A1", False),
    "conflict":  ("#EBA0AC", True),
}
```

> 信号機 🔵: PRD §5.2.1 で値・既存 tcss との対応まで明示。`STATUS_DISPLAY_SYMBOL` の隣に
> 配置すれば既存スタイルに完全一致。

#### widgets/git_info_panel.py に追加

```python
# 🔵 PRD §5.3 — OptionList Option 用の Rich Text を構築する純粋関数。
# refresh_status() の中から呼び出される。テスト容易性のため module-level に置く。
def format_changed_file_label(cf: ChangedFile) -> rich.text.Text: ...
```

仕様:

- `basename = PurePosixPath(cf.rel_path).name`
- `parent   = PurePosixPath(cf.rel_path).parent`
- `color, bold = STATUS_CODE_COLOR[cf.code]`
- `symbol_style = Style(color=color, bold=bold)`
- `parent == PurePosixPath(".")` のとき: `Text.assemble((cf.symbol, symbol_style), " ", basename)`
- それ以外: `Text.assemble((cf.symbol, symbol_style), " ", basename, "\n   ", (parent.as_posix(), "dim"))`
- `no_wrap` / `overflow` は既存挙動（`Text(no_wrap=True, overflow="ellipsis")`）に合わせる。
  ただし `Text.assemble` は引数で渡せないため、生成後に `text.no_wrap = True` /
  `text.overflow = "ellipsis"` を代入する。

> 信号機 🟡: `_HScrollOptionList._update_lines` が複数行 Option の `get_height` 戻り値を
> 仮想高さとして既に集計するため virtual_size 計算は問題なく動くと推定（PRD R-01）。
> 実機確認で安全マージン。

#### widgets/git_info_panel.py の `refresh_status()` 内ループ

```python
# Before (git_info_panel.py:183-186):
for cf in files:
    label = f"{cf.symbol}  {cf.rel_path}"
    prompt = Text(label, no_wrap=True, overflow="ellipsis")
    option_list.add_option(Option(prompt, id=str(cf.abs_path)))

# After:
for cf in files:
    prompt = format_changed_file_label(cf)
    option_list.add_option(Option(prompt, id=str(cf.abs_path)))
```

### 既存資産との整合（既読確認済）

| 既存 | 現状 | 本 plan での扱い |
|------|------|------------------|
| `services/git_info.py` `STATUS_DISPLAY_SYMBOL` (85-92), `ChangedFile` (102-116), `StatusCode` (13-20) | 既存のまま | 不変。直下に `STATUS_CODE_COLOR` を追加のみ。 |
| `widgets/git_info_panel.py:159-187` `refresh_status()` | `f"{symbol}  {rel_path}"` を `Text(..., no_wrap=True, overflow="ellipsis")` で詰めている | ループ本体を `format_changed_file_label(cf)` 呼び出しに置換。それ以外（ヘッダ、非 git フォールバック、`option.id` 規約、Message post 経路）は不変。 |
| `widgets/git_info_panel.py` `_HScrollOptionList` (36-120) | `get_height` 戻り値を line_cache に積み、`virtual_size.width` を最大最適幅に拡張する実装 | 不変。複数行 Option をネイティブにサポートできる前提で再利用。 |
| `commands/tui_app.tcss:78-83` `directory-tree--git-*` | tree 側のカラーパレット | 参照元（HEX 値の真実源）として温存。CSS 自体の変更は原則なし（必要時に `#git-list` の `option-list--option { padding: 0; }` を追加検討）。 |
| `tests/test_git_info_panel_options.py:163-165` | `"M   a.txt"`, `"??  sub/b.py"`, `"A   c.md"` を `assert ... in labels` | 新フォーマットに合わせて期待値を更新。`a.txt` `c.md` はルート直下なので 1 行（`"M  a.txt"` など）、`sub/b.py` は 2 行（`"??  b.py\n   sub"` 相当）。 |
| `tests/test_git_info_panel.py:392-394` `test_panel_with_real_git_repo_dirty_status` | `"file.txt" in label` および `"M" in label` | `file.txt` はルート直下なので 1 行のまま。アサーションは substr 検査で形式変更後も通る想定。実行で確認。 |
| `tests/test_tui_app_git_panel.py` | OptionList の id ベースで操作（ラベル文字列を assert していない）| 不変で通る想定。`_option_id_index` は `opt.id` を見るだけで形式に依存しない。 |

### 信号機サマリ

- 🔵 多数: PRD §5 で値・関数仕様まで決まっており、既存 `STATUS_DISPLAY_SYMBOL` パターンに完全に沿う。
- 🟡 1 件: `_HScrollOptionList` の virtual_size / get_height パスで複数行 Option が想定通り
  描画されるか（実機確認で担保。問題があれば段落 PRD §8.1 に従いフォールバック計算を検討）。
- 🔴 なし。

## Task Dependency Graph

```
001-status-code-color (services 定数追加)
        │
        └──▶ 002-format-changed-file-label (純粋関数 + 単体テスト)
                │
                └──▶ 003-refresh-status-refactor (refresh_status() ループ置換)
                        │
                        └──▶ 004-update-existing-tests (旧ラベル assert を更新)
                                │
                                └──▶ 005-verify-and-docs (実機確認 + Lint + plan 反映)
```

- 001 は色・bold の dict 1 個追加のみ。
- 002 で純粋関数を実装し、ルート直下 / 深い階層 / 全 6 StatusCode で単体テスト。
- 003 は Widget 側のループ置換（外部 API 不変）。
- 004 で既存テストの期待値を新フォーマットに揃え、e2e 経路（id ベース選択）が無傷であることを確認。
- 005 で `uv run pytest` / `uv run ruff check .` / `uv run ruff format --check .` / 実機 TUI 起動で
  深い階層・ルート直下・色付きステータスの 3 ケースを目視確認。

## Cross-Plan Dependencies

- **`git-panel-enhance`** plan（タスク 001-007、進行中）の成果物（`STATUS_DISPLAY_SYMBOL` /
  `ChangedFile` / `_HScrollOptionList` / `refresh_status()` 構造）に上乗せする変更。
  本 plan は同 plan の `verify-2026-04-27.md` 完了後に着手すること（PRD §9.2）。
- **`tree-git-status-color`** plan 由来の `tui_app.tcss:78-83` のカラー定義を本 plan の
  `STATUS_CODE_COLOR` に転記する。HEX 値変更時は両者を同期する必要がある（保守メモ）。
