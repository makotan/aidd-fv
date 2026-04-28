---
name: click_to_copy_path-research
description: クリック→クリップボードコピー機能の技術調査結果
type: session
---

# ラバーダックセッション - 調査結果

**最終更新**: 2026-04-28 18:13:52

[← インデックスに戻る](./index.md)

---

## 調査1: 中央ペインのUI構造

**実施日時**: 2026-04-28 18:13:52
**目的**: クリック対象UIの実装場所を特定する

### 調査方法
- `grep` で関連シンボル検索、`Read` で `file_view_pane.py` / `annotated_text_area.py` を確認

### 調査結果

#### ファイル名ヘッダ
- 実装: `src/aidd_fv/commands/widgets/file_view_pane.py:128-129`
  - `Horizontal(id="file-view-titlebar")` の中の `Static("", id="file-view-path")`
  - 内容は `_format_relative_path(current_path, cwd)` で算出した cwd 相対パス
  - `_update_titlebar_path()` で `truncate_path_left()` により左側 ellipsis 省略あり
- 表示テキストは省略済みなので、コピー時には**省略前の生パス**を持つフィールドが必要

#### 行番号 (View タブ)
- 実装: `src/aidd_fv/commands/widgets/annotated_text_area.py:68` `AnnotatedTextArea(TextArea)`
  - `show_line_numbers=True` で TextArea 標準の gutter に行番号が描画される
  - gutter 末尾セルは `render_line()` で変更行マーカー (added/modified/deleted) を描画
- Textual の TextArea には公開 API として `get_target_document_location(event)` 系がある（要検証）

#### Diff タブ
- 実装: `src/aidd_fv/commands/widgets/diff_view.py:DiffView` (Static 派生)
- Rich Text で一括描画。**行ごとのクリック検出は標準では難しい**
  - `diff_renderer.py:243` で `+`/`-`/` ` のサイン文字を行頭に描画
  - Rich Text 単位なので Textual の `on_click` では行番号を直接得られない（座標→行算出が必要）

### 関連ファイル
- [src/aidd_fv/commands/widgets/file_view_pane.py](../../src/aidd_fv/commands/widgets/file_view_pane.py)
- [src/aidd_fv/commands/widgets/annotated_text_area.py](../../src/aidd_fv/commands/widgets/annotated_text_area.py)
- [src/aidd_fv/commands/widgets/diff_view.py](../../src/aidd_fv/commands/widgets/diff_view.py)
- [src/aidd_fv/commands/widgets/diff_renderer.py](../../src/aidd_fv/commands/widgets/diff_renderer.py)

### 結論
- **View タブのファイル名ヘッダと行番号**は `Static` / `TextArea` の `on_click` で実装可能
- **Diff タブの行番号クリック**は実装難易度が高い（座標→行マッピングが必要）
- 初期ヒアリングでユーザは「diff/ファイルビュー内のファイル名ヘッダ」と「コードの行番号表示」を選択しており、Diffタブの行番号スコープの扱いは要確認

---

## 調査2: 既存のクリップボード機能

**実施日時**: 2026-04-28 18:13:52
**目的**: 既存実装・依存パッケージの有無を確認

### 調査方法
- `grep -rn "clipboard\|pyperclip\|copy_to_clip" src --include="*.py"` でヒットなし

### 調査結果
- 既存のクリップボード機能なし
- pyproject.toml の依存に pyperclip もなし

### 結論
- 新規実装が必要
- Textual の `App.copy_to_text(text)` (OSC52 ターミナル経由) を使うか、`pyperclip` を新規依存として追加するかの選択
  - **Textual 標準** (OSC52): 追加依存なし、SSH越しでも動く、ただしターミナル対応に依存
  - **pyperclip**: 新規依存、OS API直接、確実だが Linux で `xclip`/`xsel` 必要

---

## 技術検証サマリー

### 実現可能性
- **評価**: 高（View タブのファイル名ヘッダと行番号）／ 中（Diff タブの行番号）
- **理由**:
  - ファイル名ヘッダの `Static` 単位 `on_click` は単純
  - TextArea の行番号クリックは Textual 公開 API でクリック位置→行番号変換可能と見込まれる
  - Diff の行クリックは `Static.on_click` のローカル座標から行を逆算する追加実装が要る

### リスク
1. Textual の `TextArea.on_click` で gutter (行番号エリア) と本文の区別が取れるか — 対策: gutter_width との比較ロジックを追加
2. 範囲選択中に行番号クリックが選択を解除する副作用 — 対策: `event.stop()` / 行番号クリックは別 widget 化
3. OSC52 が一部ターミナル/SSH 構成で無効 — 対策: 失敗時に通知メッセージを出す

### 推奨アプローチ
- View タブ優先実装：
  1. `file-view-path` Static をクリッカブル化（既に `Static` なので `on_click` 追加でOK）
  2. `AnnotatedTextArea` に `on_click` を追加し、gutter 領域 (x < gutter_width) なら行番号クリックとして処理
- Diff タブはフェーズ2 として、ヘッダのみまず対応／行番号は後回し
- コピー手段は **Textual の `app.copy_to_text()` を第一選択**（追加依存なし、TUI 文化に合致）

---

*調査結果は時系列順に記録されています。*
