# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-26 18:11:16

[← インデックスに戻る](./index.md)

---

## 調査1: 現状の Diff 表示実装

**実施日時**: 2026-04-26 18:11:16
**目的**: VS Code 風 diff に置き換える対象範囲を明確化する

### 調査方法
- `Read` で `src/aidd_fv/commands/widgets/file_view_pane.py` 全体
- `Grep` で `diff` キーワードを `src/aidd_fv` 配下に対して検索

### 調査結果
- Diff タブは `FileViewPane.compose` で `Static("(diff placeholder)", id="diff-static")` を 1 つ持つだけ
- `FileViewPane.show_diff(path)` (file_view_pane.py:205) で:
  1. `self._git.is_git_repo(self._cwd)` をチェック
  2. `self._git.get_diff(self._cwd, path)` で unified diff 文字列を取得
  3. `Syntax(diff_text, "diff", theme="monokai", word_wrap=True)` を `Static` に流し込む
- タブ切替時 (`on_tabbed_content_tab_activated`, file_view_pane.py:222) に lazy 取得 (NFR-001 100ms 維持のため)
- 現状は **テキストとしての diff** しか出ておらず、行番号や対比はユーザが脳内で再構築する必要がある

### 関連ファイル
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)

### 結論
- レンダリング層 (`show_diff` と `Static`) を差し替えれば VS Code 風表示に移行可能
- データ層 (`GitInfoService.get_diff`) は別途 scope 拡張が必要

---

## 調査2: `services/git_info.py` の diff 関連 API

**実施日時**: 2026-04-26 18:11:16
**目的**: 範囲(unstaged/staged/HEAD)切替を実装するための拡張箇所の把握

### 調査結果
- `get_diff(cwd, path)` (git_info.py:136) は `git diff -- <path>` (unstaged のみ) を実行
- `get_changed_lines(cwd, path)` (git_info.py:340 付近) は `git diff HEAD --unified=0 -- <path>` を使い staged+unstaged の両方をカバー
- `_run_git` は `shell=False` の安全な argv 渡し (NFR-002)
- `GitInfoService` Protocol に `get_diff` シグネチャがあるため、scope 引数を追加するときは Protocol を破壊しないよう **新メソッド追加** か **デフォルト引数** が望ましい

### 関連ファイル
- [src/aidd_fv/services/git_info.py](../../src/aidd_fv/services/git_info.py)

### 結論
- `get_diff(cwd, path, scope: Literal["unstaged","staged","head"] = "unstaged")` のデフォルト引数追加で後方互換を保てる
- `--cached` (staged) と `HEAD` (staged+unstaged) を切替可能にする

---

## 調査3: 既存の SCM ガター実装(annotated_text_area.py)

**実施日時**: 2026-04-26 18:11:16
**目的**: 配色や視覚仕様の一貫性を保つために既存の component classes を確認

### 調査結果
- `AnnotatedTextArea` は `text-area--added-line` / `text-area--modified-line` / `text-area--deleted-line` の 3 つの component class を持つ (annotated_text_area.py:48 付近)
- ガターマーカーは `▎` (added/modified) と `◢` (deleted)
- 配色は Textual の COMPONENT_CLASSES に紐付くため、テーマ準拠で扱われている

### 関連ファイル
- [src/aidd_fv/commands/widgets/annotated_text_area.py](../../src/aidd_fv/commands/widgets/annotated_text_area.py)

### 結論
- 新規 Diff ビューでも同じ component class 名を流用すれば、Textual のテーマと整合性が取れる
- 既存の SCM ガターと**配色を統一**することで一貫した UX になる

---

## 技術検証サマリー

### 実現可能性
- **評価**: 中〜高
- **理由**:
  - データ層は `_parse_diff_hunks` ですでに hunk パース実績がある
  - ただし side-by-side のレイアウト/同期スクロールは Textual の標準機能だけでは限界があり、自作のコンポーネント実装が必要
  - Textual には `DataTable` / `RichLog` / `VerticalScroll` などのスクロール基盤がある

### リスク
1. **同期スクロールの実装**
   - 対策: 単一の縦スクロールコンテナ内で水平 2 カラムを Rich.Text で描画する案(行ごとに左右をペアでレンダ)を取れば、ScrollView の同期問題を回避できる
2. **大きな diff のパフォーマンス**
   - 対策: ハンク単位での仮想スクロールは Textual では難易度高 → MVP では単純に全行を Rich.Text で構築し、計測してから virtualization を検討
3. **狭幅ターミナルでの side-by-side 不可視化**
   - 対策: 利用可能幅 < N(例: 100 col) の場合、自動的に inline ビューにフォールバックする
4. **配色テーマ**
   - 対策: 既存の `text-area--added-line` / `text-area--modified-line` の component class を再利用し、新規にも `diff-view--added` / `diff-view--removed` を CSS で定義

### 推奨アプローチ
1. **データ層**: `get_diff` に `scope` 引数を追加。`_parse_diff_hunks` を拡張して旧/新行ペアを返す `parse_diff_to_pairs(diff_text) -> list[Hunk]` を新設
2. **レンダ層**: `DiffRenderer` を新クラスとして切り出し、`render_inline(hunks)` / `render_side_by_side(hunks, width)` を提供。返り値は Rich.Text(Inline) または `Vertical` 内部の構造化レイアウト
3. **Widget 層**: `DiffView` を `Static` から **新カスタム Widget** に置換。`mode` / `scope` を reactive で持ち、トグルで再レンダする
4. **キーバインド**: Diff タブにフォーカスがあるとき: `s` = side-by-side, `i` = inline, `1`/`2`/`3` = scope (unstaged/staged/HEAD) 等(要確認)

---

*調査結果は時系列順に記録されています。*
