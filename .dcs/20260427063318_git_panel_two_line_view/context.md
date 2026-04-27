# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 06:33:18

[← インデックスに戻る](./index.md)

---

## アイデアの概要

右上の Git ペイン（`GitInfoPanel`）の更新ファイル一覧表示を、現状の「`{symbol}  {rel_path}` の 1 行表示」から「ステータス記号+ファイル名 / インデント+親ディレクトリパス」の 2 行表示に変更する。これにより、深い階層のファイルでもファイル名が一目で読める／親ディレクトリが副次情報として穏やかに見える VSCode の Source Control 風レイアウトを実現する。

クリック/Enter での選択挙動は既存の `FileChosen` Message 発火を完全に維持する（外部 API 不変 = NFR-06 維持）。

---

## ユーザーストーリー

### As a aidd-fv ユーザー
I want to 右上 Git ペインの更新ファイル一覧でファイル名を即座に視認したい
So that 深い階層 (`src/aidd_fv/commands/widgets/...`) のファイルでも、横スクロールせずに「何のファイルが変わったか」を瞬時に把握できる

---

## 要件定義

### 機能要件

1. **2 行レイアウト表示（FR-A）**
   - 説明: `OptionList` の各 Option を、1 行目「ステータス記号 + ファイル名 (basename)」、2 行目「2 スペースインデント + 親ディレクトリパス (POSIX)」の 2 行で描画する
   - 優先度: 高
   - 実現方法: `Option(prompt)` に `Text` を渡す際、改行 `\n` を含む `Text` を構築する

2. **ルート直下ファイルの 1 行フォールバック（FR-B）**
   - 説明: 親ディレクトリ部が空（`Path("README.md").parent == Path(".")`）の場合は 2 行目を出力せず、1 行のみで表示する
   - 優先度: 高
   - 実現方法: `parent = PurePosixPath(rel_path).parent`; `parent == PurePosixPath(".")` で分岐

3. **クリック単位の維持（FR-C）**
   - 説明: 1 ファイル = 1 Option として扱う。2 行どちらをクリック/Enter しても同じ `FileChosen(abs_path)` Message が発火する
   - 優先度: 高
   - 実現方法: 改行を含む単一 `Text` を 1 Option として登録する（既存 `option.id = str(abs_path)` ロジック不変）

4. **ステータス記号への色付け（FR-D）**
   - 説明: `STATUS_DISPLAY_SYMBOL` の各記号 (`A `, `M `, `D `, `R `, `??`, `UU`) を、対応する Catppuccin 系カラーで色付けする。パス行（2 行目）は dim 表示する
   - 優先度: 中
   - 実現方法: `Text` を `Text.assemble((symbol, code_style), " ", filename, "\n  ", (parent, "dim"))` で構築

### 非機能要件

- **互換性 (NFR-01)**: `GitInfoPanel.refresh_status()` の外部シグネチャと `FileChosen` Message クラスは不変
- **パフォーマンス (NFR-02)**: 表示行数が約 2 倍になるため、`_HScrollOptionList._update_lines` の get_height/get_optimal_width 計算が増えるが、対象は `list_changed_files()` の出力件数（通常 数件〜数十件）に限られるため実用上問題なし
- **テスト容易性 (NFR-03)**: 純粋関数として `format_changed_file_label(cf: ChangedFile) -> Text` を切り出してユニットテスト可能にする
- **一貫性 (NFR-04)**: ステータス色は `tui_app.tcss` の `directory-tree--git-*` 定義値と完全一致させる

---

## 技術的考慮事項

### 既存システムとの統合

- `git_info_panel.py:159-187` の `refresh_status()` 内、`for cf in files: ... add_option(...)` のラベル組み立て箇所を差し替えるだけで完結する
- `_HScrollOptionList._update_lines` は既に `get_visual(option).get_height(self.styles, inner_width - padding.width)` で動的高さを算出しているため、複数行 Option も自動で virtual_size.height に反映される（追加修正不要の見込み）
- 横スクロール用 `get_optimal_width` も Rich `Text` の最長行幅を見るため、2 行レイアウトでも正しく動作する見込み

### 技術スタック

- **TUI Framework**: Textual `OptionList`, `Vertical`, `Static`, `Text`, `Strip`
- **既存ヘルパ**: `aidd_fv.services.git_info` の `ChangedFile`, `STATUS_DISPLAY_SYMBOL`, `list_changed_files()`
- **CSS**: `tui_app.tcss` 内 `_ExplorerTree > .directory-tree--git-*` のカラー定義値（直接利用ではなく Rich Style に同色を埋め込む）

### 制約条件

- 既存 `git-panel-enhance` プランの実装（FR-04, FR-06, FR-09, FR-10）を退行させない
- `_HScrollOptionList` の横スクロールは維持する（極端に長い親ディレクトリパスがある場合の保険として）
- ステータス記号の色はハードコードではなく、`STATUS_CODE_COLOR: dict[StatusCode, str]` などの定数として `git_info_panel.py` 上部 or `services/git_info.py` に定義する

---

## ユーザーインターフェース

### 表示例（mock）

```
🌿 main
M  git_info_panel.py
   src/aidd_fv/commands/widgets
A  test_git_info_panel_options.py
   tests
M  README.md
M  pyproject.toml
?? .dcs/20260427063318_git_panel_two_line_view/
   .dcs
```

色（ターミナルでの見え方）:
- `M ` → 黄色 (#F9E2AF)
- `A ` → 青 (#89B4FA, staged 扱い)
- `D ` → 赤 (#F38BA8)
- `R ` → 紫 (#CBA6F7)
- `??` → 緑 (#A6E3A1, untracked)
- `UU` → 赤+太字 (#EBA0AC, conflict)
- 親ディレクトリ行 → dim

### データフロー

1. `refresh_status()` が `list_changed_files(cwd, root)` を呼ぶ（変更なし）
2. 各 `ChangedFile` を `format_changed_file_label(cf)` に渡し、Rich `Text` を取得
3. `option_list.add_option(Option(text, id=str(cf.abs_path)))` で登録（id 設定は不変）
4. ユーザークリック/Enter → `OptionList.OptionSelected` → `on_option_list_option_selected` → 既存の `FileChosen` 発火経路（不変）

---

## 疑問点・未解決事項

- [x] 2 行目に表示するのは親ディレクトリのみ → ✅ 解決（ルート直下なら 2 行目省略）
- [x] 選択単位は 1 ファイル = 1 Option → ✅ 解決
- [x] ステータス記号に色付けする → ✅ 解決
- [ ] 既存 `git-panel-enhance` プラン（タスク 001-007）の verify-2026-04-27 完了直前の段階で、本変更を「タスク 008」として追加するか、新規プランを切るかは PRD レビュー時に判断
- [ ] `STATUS_CODE_COLOR` の定数を `services/git_info.py`（UI 非依存層）に置くか、`widgets/git_info_panel.py`（UI 層）に置くかは設計判断（現状の `STATUS_DISPLAY_SYMBOL` は services 層にある → 整合性をとるなら services 層が望ましい）

---

*このコンテキストは対話を通じて継続的に更新されています。*
