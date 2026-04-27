# ラバーダックセッション - インデックス

**開始日時**: 2026-04-27 13:35:44
**最終更新**: 2026-04-27 13:35:44
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
TUI (`aidd-fv tui`) に AI 機能を本格的に作り込みたい。
ローカル LLM (LM Studio) を最優先、クラウド LLM (Anthropic / OpenAI / OpenRouter) を次点で利用できるようにする。
プロバイダ設定は `config.yaml` に保存し、HelpScreen に「AI」タブを追加して
現在の設定値および直近の通信エラーを確認できるようにする。
MVP では AI チャットの安定動作を優先し、将来的には hermes-agent の機能をフル活用する。

### カテゴリ
新機能の追加（既存 AIChatPanel / ai_agent.py を活用した拡張）

### 優先度
中（exploratory）— ユーザーが構想を整理しつつ進めたい段階

### 現在のステータス
- **イテレーション**: 2/10
- **フェーズ**: PRD 作成完了
- **進捗**: 初期ヒアリング完了、技術調査完了、要件確定、PRD 作成完了

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document

---

## クイックサマリー

### 主要な要件
1. ローカル LLM (LM Studio, OpenAI 互換) を最優先で接続できる
2. クラウド LLM (Anthropic / OpenAI / OpenRouter) を従来どおり利用できる
3. プロバイダ選択・接続情報を `config.yaml` の `ai` セクションに永続化
4. HelpScreen に「AI」タブを追加し、現在の設定と直近の通信エラーを表示
5. 既存 AIChatPanel を provider 抽象に対応させる

### 技術的な考慮事項
- hermes-agent (`run_agent.AIAgent`) は `base_url` / `api_key` / `provider` / `model` を受け付ける
- LM Studio は OpenAI 互換 (`http://localhost:1234/v1`) なので `base_url` 切替で接続可能
- 通信エラーは `AICallError` をキャッチして「最終エラー」として保持し AI タブで表示
- `AppConfig` は frozen dataclass で YAML I/O 済み、`ai` セクションを後方互換で追加

### 次のステップ
- PRD レビュー → 実装タスクへの分解（kairo-tasks 等）
