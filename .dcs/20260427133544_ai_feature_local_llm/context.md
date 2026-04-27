# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 13:38:00

[← インデックスに戻る](./index.md)

---

## アイデアの概要

`aidd-fv tui` の右下ペインに既に AIChatPanel が存在し、hermes-agent 経由で
クラウド LLM (Anthropic 等) と会話できる。これを以下のとおり拡張する:

1. **ローカル LLM (LM Studio) を最優先** で接続できるようにする
2. プロバイダ・接続情報を **config.yaml の `ai` セクション** に永続化
3. HelpScreen の TabbedContent に **「AI」タブ** を追加し、現在の設定値と
   直近の通信エラーを表示できるようにする
4. **MVP は AI チャットの安定動作** を最優先。設定編集 UI は MVP 対象外
   （config.yaml 直編集で良い）
5. 将来的には hermes-agent のツール実行・コンテキスト機能をフル活用

---

## ユーザーストーリー

### As a aidd-fv ユーザー（開発者）
**I want to** ローカル LLM (LM Studio) を既定で使い、必要に応じてクラウド LLM
にもフォールバック/切替できるようにしたい
**So that** トークン課金を気にせずチャットでき、機密コードが社外に出ない安心感を持ち、
オフライン環境でも AI 補助を受けられるようにしたい

### As a aidd-fv ユーザー
**I want to** AI チャットが応答しないとき、その原因（API キー不足、ローカル
サーバ未起動、モデル名誤りなど）をすぐ把握したい
**So that** 設定ミスを自力でデバッグでき、AI 機能の信頼性が損なわれない

---

## 要件定義

### 機能要件 (MVP)

1. **AI プロバイダ抽象**
   - 説明: `ai_agent.py` を拡張し、`provider` / `base_url` / `api_key` / `model`
     を引数として受け取れる `create_ai_agent()` にする
   - 優先度: 高
   - 実現方法: hermes-agent の `AIAgent(base_url=..., api_key=..., model=...)` を活用

2. **AppConfig.ai セクション**
   - 説明: `config.yaml` に `ai` セクションを追加。`provider`(local|cloud),
     `local: { base_url, model, api_key }`, `cloud: { model }` を保持
   - 優先度: 高
   - 実現方法: `AppConfig` dataclass に `AIConfig` 子オブジェクトを追加。
     後方互換 (キー欠落時はデフォルト値で起動) を維持

3. **AIChatPanel と AIAgent の最終エラー保持**
   - 説明: `AIAgent` Protocol に `last_error: str | None` を追加し、
     直近の `chat()` で発生した例外メッセージとタイムスタンプを保持
   - 優先度: 高
   - 実現方法: `_HermesAdapter` 内で `AICallError` 発生時に保存。
     `agent=None` (起動時失敗) の場合は `create_ai_agent` が
     `(None, error_reason)` を返すよう変更

4. **HelpScreen の AI タブ**
   - 説明: 既存 `TabbedContent` に `TabPane("AI", id="help-tab-ai")` を追加。
     現在のプロバイダ・モデル・base_url・最終エラー を表示
   - 優先度: 高
   - 実現方法: `HelpScreen.__init__` に `agent: AIAgent | None` を渡す。
     `compose()` で AI タブをマウント。エラーは赤色で表示

5. **CLI / 起動フロー**
   - 説明: `tui` サブコマンドで `--no-ai` 以外に `--ai-provider local|cloud` を
     追加（オプショナル、未指定なら config.yaml の値を使う）
   - 優先度: 中
   - 実現方法: `commands/tui.py` を更新

#### 除外する機能 (フェーズ2以降)
- 設定値の TUI 内インライン編集 (現状は config.yaml 直編集)
- hermes-agent のツール実行（terminal/file 編集等）の解禁
- 複数 LLM の同時並列呼び出し / フォールバックの自動切替
- 会話履歴の永続化 (TASK-010 範囲外)

### 非機能要件
- **パフォーマンス**: AI チャット呼び出しは既存の `@work(thread=True)` を継承し
  UI ブロックなし（NFR-002）
- **セキュリティ**: API キーは config.yaml に **保存しない方針** をデフォルトとし、
  環境変数を優先。LM Studio などローカルでは `api_key=""` で良い
- **可用性**: hermes-agent import 失敗、ローカルサーバ未起動、API キー未設定の
  どのケースでも起動は止めず `agent=None + last_error` 経路で進む
- **保守性**: 既存テスト (test_ai_chat_panel.py 等) を壊さず、
  `AIAgent` Protocol の追加メソッドはオプショナルにする

---

## 技術的考慮事項

### 既存システムとの統合
- `services/ai_agent.py` の `_HermesAdapter` を拡張
- `services/config.py` の `AppConfig` に `ai` フィールド追加 (frozen dataclass の制約に注意)
- `commands/widgets/help_screen.py` に AI タブを追加
- `commands/widgets/ai_chat_panel.py` は変更最小（`agent.last_error` を空ログに表示する程度）
- `commands/tui.py` で agent 生成パスを変更

### 技術スタック
- Python 3.12 / Typer / Textual (TUI) / hermes-agent / pyyaml
- 追加依存はゼロを目指す（hermes-agent と pyyaml で完結）

### 制約条件
- frozen dataclass のため `AppConfig` の構造変更は新規作成パス必須
- config.yaml の version=1 を維持しつつ後方互換のキー追加にする
- ruff / pytest が通ること

---

## ユーザーインターフェース

### 画面・機能一覧
1. **HelpScreen / AI タブ**
   - 現在のプロバイダ (`local` / `cloud`)
   - 現在のモデル名
   - base_url (local の場合)
   - API キー状態 (cloud: `ANTHROPIC_API_KEY` 等の有無を `(set)` / `(missing)` で表示)
   - 最終エラー (赤字、タイムスタンプ付き)
   - config.yaml のパスを末尾に表示

2. **既存 AIChatPanel**
   - 起動時に `last_error` があれば disable された Input の placeholder に短縮表示

### データフロー
1. 起動時 `tui()` → `load_config()` → `create_ai_agent(cfg.ai, ...)`
2. provider=local の場合 → `_create_hermes(base_url=..., api_key="", model=...)`
3. provider=cloud の場合 → 既存の env-based 経路
4. AIChatPanel が `agent.chat()` を呼ぶ → 例外時 `AICallError` を `agent._last_error` に格納
5. ユーザーが `?` で HelpScreen を開く → AI タブで `agent.last_error` を表示

---

## 疑問点・未解決事項

- [x] ローカル LLM ランタイムの選定 → LM Studio
- [x] クラウド LLM 範囲 → 現状維持
- [x] 設定画面 UI 配置 → HelpScreen の AI タブ
- [x] MVP 範囲 → チャット + 切替 + 表示 + エラー把握
- [ ] (将来) TUI 内インライン編集の優先度 → フェーズ 2 で議論
- [ ] (将来) hermes-agent のツール実行の解禁基準 → フェーズ 3 で議論

---

*このコンテキストは対話を通じて継続的に更新されています。*
