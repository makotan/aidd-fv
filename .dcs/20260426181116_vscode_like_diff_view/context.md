# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-26 18:11:16

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv の TUI アプリ(Typer + Textual)の Diff タブを、現在の「unified diff テキストに色付け」表示から、**VS Code に近い視覚的 diff ビュー** に刷新する。

具体的には:
- Side-by-side(左:旧 / 右:新)と Inline(変更前後を縦に積む)の両モードを提供
- ユーザがキーバインドで両モードを切替可能
- Diff 対象範囲(unstaged / staged / HEAD)も切替可能
- 行番号・色付き背景・ガターなど VS Code 同等の視覚要素

---

## ユーザーストーリー

### As a aidd-fv の利用者(開発者)
I want to TUI 上の Diff タブで VS Code のような側面比較表示やインライン表示を切替えながら閲覧できる
So that ターミナルから抜けずに変更内容を視覚的に把握できる

---

## 要件定義

### 機能要件
1. **Side-by-side / Inline ビューの両対応**
   - 説明: Diff タブ内で左右 2 ペイン(旧/新) と上下 inline の 2 つのレンダリングを切替できる
   - 優先度: 高
   - 実現方法: 未確定。Textual の `Horizontal` + 2 つの `RichLog`/`Static`/`DataTable` を同期スクロールする案、もしくは既存の Syntax レンダラを継続しつつビュー構築側でレイアウトする案を比較

2. **対象範囲の切替**
   - 説明: 表示する diff の対象を unstaged / staged(=`--cached`) / HEAD の 3 種類で切替可能
   - 優先度: 高
   - 実現方法: `services/git_info.py:get_diff` を拡張し、引数で範囲を受ける

3. **VS Code 風の視覚要素**
   - 説明: 行番号、削除/追加の色付き背景、ガター(±)、ハンク間の区切り
   - 優先度: 高(MVP に含む)
   - 実現方法: Textual の `Rich.Text` でセルごとに style を当てる

4. **(将来) Word-level diff**
   - 説明: 変更行内で語単位の差分強調
   - 優先度: 中(MVP 後)

### 非機能要件
- **パフォーマンス**: 既存 NFR-001(ファイル選択 100ms) を壊さない。大きな diff (>5000 行) でも操作応答が劣化しない遅延描画
- **保守性**: 既存テスト( `tests/test_file_view_pane.py` 等)を活かし、レンダリング層と git アクセス層を分離
- **テスト容易性**: `services/git_info.py` の Protocol(GitInfoLike) を維持し、Fake で差し替え可能

---

## 技術的考慮事項

### 既存システムとの統合
- `src/aidd_fv/commands/widgets/file_view_pane.py` の `FileViewPane` に Diff タブが内包されている
- diff 取得は `services/git_info.py:get_diff(cwd, path)` 経由
- SCM ガター(`annotated_text_area.py`)は `_parse_diff_hunks` で `git diff HEAD --unified=0` を解析しており、本機能と意味論を揃える必要

### 技術スタック
- **TUI**: Textual
- **Rendering**: rich.syntax.Syntax / rich.text.Text
- **Backend**: `git` サブプロセス
- **言語**: Python 3.x + uv + Typer

### 制約条件
- ターミナルの幅が狭い場合 side-by-side は実用にならない可能性 → 自動 fallback すべきか要検討
- 色は Textual のテーマと整合させる必要(monokai 固定はやめるべきか?)

---

## ユーザーインターフェース

### 画面・機能一覧
1. **Diff タブ(FileViewPane 内)** - 既存タブを刷新
2. **モード切替インジケータ** - どのビュー/範囲が選択されているか分かる小さなヘッダ

### データフロー
```
ファイル選択 → タブを Diff に切替
  → FileViewPane.show_diff(path)
    → GitInfoLike.get_diff(cwd, path, scope)   # scope: unstaged|staged|HEAD
    → DiffRenderer.render(diff_text, mode)     # mode: side_by_side|inline
    → 各種 Static/RichLog に Rich.Text を流し込み
```

---

## 決定事項(イテレーション 2 確定)

- [x] **ビュー切替キーバインド**: `s` = side-by-side / `i` = inline (Diff タブ focus 時)
- [x] **範囲切替キーバインド**: `1` = unstaged / `2` = staged(`--cached`) / `3` = HEAD(staged+unstaged)
- [x] **デフォルト**: side-by-side + HEAD scope (VS Code 同等)
- [x] **Word-level diff**: MVP に含める。`difflib.ndiff` などで語トークン単位の差分強調
- [x] **狭幅ターミナル時**: 利用可能幅が閾値(例: 100 col)未満なら自動で inline へ fallback
- [x] **配色**: Textual テーマ準拠。`text-area--added-line` / `text-area--modified-line` / `text-area--deleted-line` を再利用 + 必要に応じて `diff-view--added-bg` / `diff-view--removed-bg` / `diff-view--word-added` / `diff-view--word-removed` を新設

## 残課題(MVP 後 or 実装時に判断)

- [ ] 大きな diff の遅延描画(まずは計測してから virtualization の要否を判断)
- [ ] バイナリファイル: `git diff` の "Binary files differ" を専用フォールバックで表示
- [ ] 巨大ファイル: `core.bigFileThreshold` 超過時のフォールバック
- [ ] 改行差異(CRLF/LF) の見え方: 本タスクでは git のデフォルト動作に従う(--text オプションは不使用)

---

*このコンテキストは対話を通じて継続的に更新されています。*
