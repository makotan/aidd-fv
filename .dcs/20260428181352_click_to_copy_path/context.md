---
name: click_to_copy_path-context
description: 機能要件と技術コンテキストの整理
type: session
---

# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-28 18:14:30

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv（Textual TUI）の中央ペインで、ファイル参照を素早くクリップボードへ取得したい。
- ファイル名ヘッダクリック → `path/filename`
- コード行番号クリック → `path/filename:line`
- 範囲選択中に行番号クリック → `path/filename:start-end`

目的: コピーした文字列をAI（Claude Code 等）に貼り付けてファイル参照させる。

---

## ユーザーストーリー

### As a aidd-fv ユーザー（開発者）
I want to ファイル名や行番号をクリックして即座にパス情報をクリップボードへコピー
So that AI への参照付き質問を素早く組み立てられる

---

## 要件定義

### 機能要件
1. **F-1: ファイル名ヘッダのクリックコピー**
   - 中央ペイン上部 `Static#file-view-path` をクリック → cwd 相対パスを OSC52 でコピー
   - コピーする文字列は省略前の生パス（`_format_relative_path(_current_path, _cwd)` の戻り値そのまま）
   - ファイル未ロード時 (`_current_path is None`) は no-op
   - 優先度: 高

2. **F-2: 行番号クリックでのコピー（Viewタブ）**
   - `AnnotatedTextArea` の gutter (行番号エリア) クリック → `path/filename:N`
   - クリック位置の x が `gutter_width` 未満のときのみ作動（テキスト本体クリックは既定動作）
   - 範囲選択 (`selection.start != selection.end`) があるときは `path/filename:start-end`
   - 単一行選択 (start_row == end_row) は `:N` 表記
   - 優先度: 高

3. **F-3: コピー成功フィードバック**
   - titlebar (`Horizontal#file-view-titlebar` または `Static#file-view-path`) に一時的なハイライトクラス付与
   - 約 600ms 後に CSS class を除去
   - 優先度: 高

### 非機能要件
- **互換性**: 既存テスト（FileViewPane / AnnotatedTextArea / DiffView 周辺）を破壊しない
- **保守性**: 新規 Widget は作らない。既存 `FileViewPane` / `AnnotatedTextArea` への薄い追加
- **応答性**: クリック→コピー応答 < 50ms
- **依存追加**: なし（Textual 標準 `App.copy_to_text` のみ使用）

---

## 技術的考慮事項

### 既存システムとの統合
- `FileViewPane._current_path` / `_cwd` を参照可能
- `_format_relative_path` ヘルパが既にあり、cwd 外ファイルは絶対パスフォールバック
- `AnnotatedTextArea.selection` reactive と `Selection.start/end` が利用可能
- Textual の `TextArea` は `gutter_width` プロパティを持ち、`event.x` との比較で gutter 領域判定可能

### 技術スタック
- TUI: Textual
- クリップボード: Textual `App.copy_to_text(text)` (OSC52)
- 言語: Python 3.x + Typer

### 制約条件
- Diff タブは MVP 範囲外（フェーズ2で検討）
- OSC52 が無効なターミナルでは可視のエラー出力なし（Textual 標準挙動に任せる）
- gutter エリアの正確なクリック判定は textual の TextArea 内部実装に依存（要動作確認）

---

## ユーザーインターフェース

### クリック対象（MVP）
1. **`Static#file-view-path`** — ファイル名ヘッダ
2. **`AnnotatedTextArea` の gutter 領域** — 行番号クリック

### 除外（フェーズ2）
- DiffView 内のヘッダ・行番号
- ファイルツリー内のファイル名

### データフロー
```
クリック
 ├─ ヘッダ:    Static.on_click → FileViewPane が _current_path/_cwd から相対パス算出
 │                              → app.copy_to_text(path) → titlebar をハイライト
 └─ gutter:   AnnotatedTextArea.on_click → x < gutter_width なら処理開始
              → クリック行 (Y + scroll_y + 1) を取得
              → selection が非空かつ複数行なら start-end、単一行/空なら :N のみ
              → 親 FileViewPane へメッセージ post → app.copy_to_text → ハイライト
```

---

## 設計の詳細

### ヘッダクリック（F-1）
- 実装場所: `FileViewPane.on_click` または titlebar Static にカスタム handler
- 既存 Static に直接 `on_click` を追加するパターンが最もシンプル
- 設計案: `FileViewPane` 内に `_copy_path_to_clipboard()` private メソッドを作り、Static の `on_click` から呼ぶ

### 行番号クリック（F-2）
- `AnnotatedTextArea.on_click(event: Click)` を override
- `event.x` が `self.gutter_width` 未満のときのみ作動
- クリック行: `event.y + self.scroll_offset.y + 1`（1-origin）
- 範囲選択考慮: `self.selection` で判定、`Selection` の `start` / `end` の Location からそれぞれ row を取り出す
- 取り出し後、親 (FileViewPane) に `LineNumberClicked(line_or_range: str)` カスタムメッセージで通知

### ハイライト（F-3）
- CSS クラス `file-view-titlebar--copied` を新設（背景色 $accent or $success）
- `set_timer(0.6, self._unhighlight)` で除去
- 二重クリック中は最後のタイマー優先（既存タイマーをキャンセル）

---

## テスト方針

### 単体テスト（pytest + Textual Pilot）
- `FileViewPane`: クリックでクリップボードに正しいパスが渡るか（`app.copy_to_text` をモック）
- `FileViewPane`: ファイル未ロード時のヘッダクリックは no-op
- `AnnotatedTextArea`: gutter 内クリックで行番号メッセージが post されるか
- `AnnotatedTextArea`: 本文クリックでは既定動作（カーソル移動）になるか
- `AnnotatedTextArea`: 選択範囲ありでクリック → `:start-end` 形式
- `AnnotatedTextArea`: 単一行選択でクリック → `:N` 形式
- ハイライト: クリック後に CSS class が付与され、タイマー後に外れるか

### 統合テスト
- View タブで実ファイルを開き、Pilot でヘッダ/gutter をクリックしてコピー検証

---

## 疑問点・未解決事項（クローズ済）

- [x] Diff タブも MVP に含めるか？ → **View タブのみ**
- [x] フィードバックは何をする？ → **titlebar ハイライト**
- [x] 範囲選択中のViewタブで行番号クリックされたら？ → **:start-end でコピー**
- [x] コピー方式 → **Textual `App.copy_to_text`（OSC52）**
- [x] cwd 外ファイル → **既存 `_format_relative_path` の絶対パスフォールバック流用**
- [x] ファイル未ロード時 → **no-op**
- [x] 単一行選択時の表記 → **`:N`（`:N-N` ではない）**

---

*このコンテキストは対話を通じて継続的に更新されています。*
