---
name: click_to_copy_path-index
description: ファイルパス・行番号クリックでクリップボードコピーするセッションの目次
type: session
---

# ラバーダックセッション - インデックス

**開始日時**: 2026-04-28 18:13:52
**最終更新**: 2026-04-28 18:21:00
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
中央ペイン（FileViewPane）のファイル名ヘッダと、コードの行番号をクリックすると、`path/filename` または `path/filename:行数` 形式でクリップボードへコピーする。後からAIに渡してファイル参照させるのが目的。

### カテゴリ
新機能の追加

### 優先度
高 - すぐに必要

### 現在のステータス
- **イテレーション**: 2/10
- **フェーズ**: PRD作成完了
- **進捗**: View タブ MVP の仕様確定、PRD 起票済み

---

## セッションファイル一覧

- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)
- [PRD](./prd.md) - 作成完了

---

## クイックサマリー

### 主要な要件
1. ファイル名ヘッダクリックで `path/filename` をコピー
2. 行番号クリックで `path/filename:line` をコピー
3. AIへの情報引渡しが目的

### 技術的な考慮事項
- Textual TUI（マウスクリックは `on_click` で取得可能）
- View タブは `AnnotatedTextArea`、Diff タブは `DiffView`(Static派生) で実装が異なる
- クリップボードコピー方式（OSC52 / pyperclip）は要決定

### 主要決定事項
- スコープ: View タブのみ（ヘッダ + 行番号）
- フィードバック: titlebar を約 600ms ハイライト
- コピー手段: Textual `App.copy_to_text`（OSC52、追加依存なし）
- 範囲選択時: `:start-end` 形式、単一行選択は `:N`

### 次のステップ
- PRD レビュー後、実装フェーズへ
- 影響範囲分析や TDD 開始する場合は `/tsumiki:dcs:impact-analysis` や `/tsumiki:tdd-requirements` の利用検討
