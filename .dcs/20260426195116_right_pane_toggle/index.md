# ラバーダックセッション - インデックス

**開始日時**: 2026-04-26 19:51:16
**最終更新**: 2026-04-26 19:55:00
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
TUI の右ペイン (Git + AI Chat) を Header 右端のトグルボタン 1 クリックで開閉できるようにする。
キーボードショートカットも追加し、開閉状態は `config.yaml` に永続化する。

### カテゴリ
既存機能の改善（UI/UX）

### 優先度
中

### 現在のステータス
- **イテレーション**: 2/10
- **フェーズ**: PRD作成完了
- **進捗**: 初期ヒアリング → 設計方針確定 → PRD作成

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document

---

## クイックサマリー

### 主要な要件
1. Header 右端に右ペイン開閉トグルボタンを配置（1 クリック ON/OFF）
2. キーボードショートカット (`Ctrl+B` 想定) も追加
3. 閉じる前の幅を記憶し、再度開く時に復元
4. 開閉状態を `config.yaml` の `panes.right_visible` に永続化

### 技術的な考慮事項
- Textual `Header` ウィジェットへのボタン追加は、`compose()` のオーバーライドまたは自前の Horizontal で代替する必要あり
- 右ペイン非表示時は隣接する `Splitter`（`#splitter-right`）も非表示にする
- `clamp_widths` / `_max_tree_w` / `_max_right_w` のロジックが「右ペイン非表示」状態を考慮する必要がある
- 既存 `AppConfig` スキーマに `right_visible: bool` を追加し version は据え置き（後方互換: 欠落時は `True` 扱い）

### 次のステップ
- PRD レビュー
- 承認後、`tsumiki:dev-plan` または `tsumiki:kairo-tasks` でタスク分割

---

*セッションの詳細は各ファイルを参照してください。*
