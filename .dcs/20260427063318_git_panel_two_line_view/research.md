# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-27 06:33:18

[← インデックスに戻る](./index.md)

---

## 調査1: 現状の GitInfoPanel 実装

**実施日時**: 2026-04-27 06:33
**目的**: 変更箇所を特定し、影響範囲を把握する

### 調査方法
- `Read` ツールで `src/aidd_fv/commands/widgets/git_info_panel.py` を全文確認

### 調査結果
- `GitInfoPanel.refresh_status()` (src/aidd_fv/commands/widgets/git_info_panel.py:159-187) が更新ファイル一覧の組み立てを担当している
- 現状のラベル組み立ては以下の 1 行のみ:
  ```python
  label = f"{cf.symbol}  {cf.rel_path}"
  prompt = Text(label, no_wrap=True, overflow="ellipsis")
  option_list.add_option(Option(prompt, id=str(cf.abs_path)))
  ```
- `_HScrollOptionList` (src/aidd_fv/commands/widgets/git_info_panel.py:36-120) は横スクロール対応のサブクラス
- `FileChosen` Message (src/aidd_fv/commands/widgets/git_info_panel.py:130-136) は `option.id` から `Path` を復元する

### 関連ファイル
- [src/aidd_fv/commands/widgets/git_info_panel.py](../../src/aidd_fv/commands/widgets/git_info_panel.py)

### 結論
変更点は `refresh_status()` 内の `for cf in files:` ループ内の Text 構築ロジックのみ。`option.id = str(cf.abs_path)` の規約と `FileChosen` の経路は完全に維持できる。

---

## 調査2: ChangedFile / STATUS_DISPLAY_SYMBOL の構造

**実施日時**: 2026-04-27 06:33
**目的**: 表示に必要なデータが既に揃っているか確認

### 調査方法
- `Read` で `src/aidd_fv/services/git_info.py` を確認

### 調査結果
- `ChangedFile` (src/aidd_fv/services/git_info.py:102-115):
  - `abs_path: Path`（resolve 済み絶対パス）
  - `rel_path: str`（root 起点の POSIX 相対パス）
  - `code: StatusCode`
  - `symbol: str`
- `STATUS_DISPLAY_SYMBOL` (src/aidd_fv/services/git_info.py:85-92):
  ```python
  {
      "modified": "M ", "staged": "A ", "deleted": "D ",
      "renamed": "R ", "untracked": "??", "conflict": "UU",
  }
  ```
- `StatusCode` (src/aidd_fv/services/git_info.py:13-20) は 6 値の Literal

### 関連ファイル
- [src/aidd_fv/services/git_info.py](../../src/aidd_fv/services/git_info.py)

### 結論
`rel_path` から `PurePosixPath` で basename と parent を抽出する以外、追加データは不要。`StatusCode` ごとの色定数を追加するのが自然。

---

## 調査3: 既存カラーパレット (tui_app.tcss)

**実施日時**: 2026-04-27 06:33
**目的**: ステータス記号の色付けに既存パレットを再利用するため、定義を確認

### 調査方法
- `grep` で `src/aidd_fv/commands/tui_app.tcss` の git status 関連定義を抽出

### 調査結果
```css
/* git status colors (Plan: tree-git-status-color) */
_ExplorerTree > .directory-tree--git-untracked { color: #A6E3A1; }
_ExplorerTree > .directory-tree--git-modified  { color: #F9E2AF; }
_ExplorerTree > .directory-tree--git-staged    { color: #89B4FA; }
_ExplorerTree > .directory-tree--git-deleted   { color: #F38BA8; }
_ExplorerTree > .directory-tree--git-renamed   { color: #CBA6F7; }
_ExplorerTree > .directory-tree--git-conflict  { color: #EBA0AC; text-style: bold; }
_ExplorerTree > .directory-tree--git-dir-dirty { color: #F9E2AF; }
```

Catppuccin Mocha 系のカラー。

### 関連ファイル
- [src/aidd_fv/commands/tui_app.tcss](../../src/aidd_fv/commands/tui_app.tcss)

### 結論
GitInfoPanel 側でも同じ HEX を再利用すれば、ツリー側の色付けと完全に統一されたユーザー体験になる。
- 実装方針: `STATUS_CODE_COLOR: dict[StatusCode, str]` を `services/git_info.py` に定義し、`Text((symbol, color), ...)` の形で Rich Style を埋め込む
- `conflict` のみ `bold` も付ける必要がある → `dict[StatusCode, str | Style]` か `(color, bold)` のタプル形式が望ましい

---

## 調査4: Textual OptionList の複数行 Option サポート

**実施日時**: 2026-04-27 06:33
**目的**: 1 Option = 複数行表示が技術的に可能か確認

### 調査方法
- `git_info_panel.py:45-93` の `_HScrollOptionList._update_lines` 実装を再読
- Textual の OptionList は `Visual` 抽象を介して各 Option の `get_height(styles, width)` で高さを算出する仕組み

### 調査結果
- `_update_lines` 内で:
  ```python
  line_count = (
      get_visual(option).get_height(self.styles, inner_width - padding.width)
      + option._divider
  )
  line_cache.heights[index] = line_count
  ```
- `Text("foo\nbar")` の `get_height()` は 2 を返す（改行込み）
- virtual_size.height は `len(lines)` の合計で組み立てられるため、複数行 Option は自動的にスクロール可能領域に反映される

### 関連ファイル
- [src/aidd_fv/commands/widgets/git_info_panel.py](../../src/aidd_fv/commands/widgets/git_info_panel.py) (`_HScrollOptionList`)

### 結論
**追加実装不要**で複数行 Option がサポートされる。`Text` に改行を含めるだけで動作する。

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高
- **理由**: 既存 `_HScrollOptionList` が複数行 Option を素直にサポート、必要データは `ChangedFile.rel_path` で完結、色は既存パレットの再利用で実現できる。修正は `refresh_status()` 内の Text 組み立てロジック差し替え + 純粋関数 1 つの追加 + 色定数 1 つの追加のみ。

### リスク
1. **行間 (divider/padding) の見栄え** - 対策: `OptionList` の component-styles で `option-list--option { padding: 0; }` を確認し、必要なら CSS で行間を抑える。実装後にスクリーンショットで確認。
2. **長い親ディレクトリパスでのスクロール挙動** - 対策: `_HScrollOptionList` は最長行幅 (filename or parent) のうち長い方を virtual width に採用するため自動対応。ユニットテストで複数行幅計算を確認。
3. **ターミナルカラーパレット非対応環境での色化け** - 対策: HEX 直指定で動くが、必要なら Catppuccin と互換性のある truecolor / 256 色フォールバックを Textual が自動処理する（既存ツリー側で実績あり）。

### 推奨アプローチ
- ステップ 1: `services/git_info.py` に `STATUS_CODE_COLOR: dict[StatusCode, tuple[str, bool]]` を追加（color hex, bold flag）
- ステップ 2: `widgets/git_info_panel.py` に純粋関数 `format_changed_file_label(cf: ChangedFile) -> Text` を追加
- ステップ 3: `refresh_status()` 内のラベル組み立てを `format_changed_file_label(cf)` 呼び出しに差し替え
- ステップ 4: ユニットテストを `tests/test_git_info_panel_options.py` に追加（純粋関数 + 既存 `FileChosen` 発火パスの回帰テスト）
- ステップ 5: e2e スナップショット系テスト（必要なら `tests/test_tui_app_git_panel.py`）の期待値を更新

---

*調査結果は時系列順に記録されています。*
