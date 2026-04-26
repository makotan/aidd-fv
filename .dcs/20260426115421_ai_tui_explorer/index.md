---
name: AI+TUI ファイルエクスプローラ - インデックス
description: Textual + hermes-agent ベースの AI 付き TUI ツール検討セッション
---

# ラバーダックセッション - インデックス

**開始日時**: 2026-04-26 11:54:21
**最終更新**: 2026-04-26 12:05:00
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
AI機能付きの TUI ツール。ディレクトリツリー / ファイルビュー / diff / マウス操作 / 簡易エディタ / git 情報表示を備える。
TUI ライブラリは Textual、AI 機能は hermes-agent をライブラリとして利用する。

### カテゴリ
新機能の追加（agent-tsumiki のサブコマンドとして実装）

### 優先度
中 - 近い将来必要

### 現在のステータス
- **イテレーション**: 2/10
- **フェーズ**: PRD作成完了
- **進捗**: 要件確定、PRD出力済み。レビュー待ち。

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document（未作成）

---

## クイックサマリー

### 主要な要件
1. ディレクトリツリー表示（マウス対応）
2. ファイルビュー / 簡易エディタ
3. diff 表示
4. git 情報のサイドバー表示
5. AI（hermes-agent）連携によるコード理解・編集支援

### 技術的な考慮事項
- ユーザは Textual / hermes-agent ともに初学者
- agent-tsumiki のサブコマンド（例: `agent-tsumiki tui`）として組み込む
- 既存依存は typer のみ。Textual / hermes-agent を追加する必要あり

### 次のステップ
- PRD レビュー（実装に進めるか確認）
- 影響範囲分析の必要性検討
- 実装着手なら kairo-tasks / dev-plan / dev-impl への移行
