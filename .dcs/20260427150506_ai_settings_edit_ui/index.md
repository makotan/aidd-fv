# ラバーダックセッション - インデックス

**開始日時**: 2026-04-27 15:05
**最終更新**: 2026-04-27 15:05
**ファシリテーター**: Claude Code

---

## セッション概要

### アイデア
HelpScreen (グローバル `?` で開く ModalScreen) の AI タブ上で、AI 機能 (ローカル LLM / クラウド) の設定を **変更** し、**接続テスト** を行い、**config.yaml に保存** できるようにする。現状 AI タブは表示専用 (`docs/dev/plans/ai-local-llm/plan.md` の MVP 非対象)。

### カテゴリ
既存機能の改善 (AI 機能の TUI 内設定編集)

### 優先度
Draft (未確定)

### 現在のステータス
- **イテレーション**: 3/10
- **フェーズ**: PRD 作成完了
- **進捗**: 要件確定 → `prd.md` 生成済み

---

## セッションファイル一覧

- [会話履歴](./conversation.md) - 全ての対話記録
- [整理されたコンテキスト](./context.md) - 要件と技術情報の整理
- [調査結果](./research.md) - 技術調査・コード調査の結果
- [PRD](./prd.md) - 最終的なProduct Requirements Document

---

## クイックサマリー

### 確定した方針
- HelpScreen の AI タブを**インプレース編集 UI に拡張** (Provider RadioSet / Local Input群 / API Key 保存オプトイン Checkbox / Cloud Model は表示のみ)
- 下部に `[Test] [Save] [Reset]` ボタン + ステータス Static
- Test: local=`/models` GET、cloud=一時 agent.chat("ping") を `@work(thread=True)` で実行 (タイムアウト 30 秒)
- Save は **同一フォーム値で Test 成功後のみ** 有効
- 保存後は `TuiApp.replace_ai_agent()` 経由で agent 再生成、`AIChatPanel.set_agent()` で差し替え (新設 API)
- CLI override (`--ai-*`) はセッション限り、UI 保存は config.yaml に全反映
- api_key の YAML 保存はオプトイン Checkbox
- 未保存編集の閉鎖は破棄 (確認ダイアログなし)

### 次のステップ
- PRD レビュー → `dev-plan` または `tsumiki:kairo-design` で実装設計に進む
- もしくは `dev-impl` で直接実装着手

---

*セッションの詳細は各ファイルを参照してください。*
