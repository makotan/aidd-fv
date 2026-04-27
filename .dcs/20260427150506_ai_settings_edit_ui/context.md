# ラバーダックセッション - コンテキスト

**最終更新**: 2026-04-27 15:30

[← インデックスに戻る](./index.md)

---

## アイデアの概要

aidd-fv (Textual TUI) のグローバル `?` キーで開く `HelpScreen` の AI タブを **読み取り専用→編集可** に拡張し、フォームで編集した AI 設定を **接続テスト**してから **`config.yaml` に保存**する。保存時に既存の `AIChatPanel` も新しい agent に差し替え、再起動なしで反映する。

---

## ユーザーストーリー

**As a** aidd-fv ユーザー
**I want to** TUI を起動したまま `?` 画面の AI タブで LM Studio やクラウド LLM の接続設定を編集・テスト・保存
**So that** ターミナルから出ずに AI チャット機能の接続先を試行錯誤して整え、即座にチャットを使い始めたい

---

## 要件定義 (確定版)

### 機能要件

#### F1: AI タブのインプレース編集 UI
- HelpScreen の AI タブ (`#help-tab-ai`) の表示領域を **入力フォーム** に差し替える
- フォーム要素 (上から順):
  - Provider: `RadioSet` (radio: `local` / `cloud`)
  - Local Base URL: `Input(value=ai_config.local.base_url)`
  - Local Model: `Input(value=ai_config.local.model)`
  - Local API Key: `Input(value=ai_config.local.api_key, password=True)`
  - Local API Key を保存する: `Checkbox(value=False)` ※オプトイン
  - Cloud Model: `Input(value=ai_config.cloud.model)`
- 下部に `[Test] [Save] [Reset]` ボタン (`Horizontal` レイアウト)
- ボタンの下にステータス行 (`Static`) を 1 行配置 (テスト結果・保存結果のメッセージ表示)

#### F2: 「Test」ボタンの動作
- `@work(thread=True)` で実行、UI 非ブロック
- タイムアウト **30 秒** (`@work` 内で `concurrent.futures.Future.result(timeout=30)` 等で実装)
- provider が `local` のとき: 編集中フォームの `base_url` に対して `urllib.request.urlopen(<base_url>/models, timeout=30)` で GET
  - HTTP 200 で成功
  - HTTP 4xx/5xx・接続失敗・タイムアウトで失敗
- provider が `cloud` のとき: 一時 `AIAgent` を `create_ai_agent()` で生成し `agent.chat("ping")` を試行
  - 例外が出ず文字列が返れば成功
- 実行中はボタン群を `disabled=True`、ステータス行に `テスト中...` 表示
- 結果はステータス行に `Test OK: <provider>` または `Test failed: <短いメッセージ>` で表示
- 成功した場合のみ Save ボタンを `disabled=False` にする
- フォーム値が変更されたら **再度テストが必要** (Save を再 disabled に戻す)

#### F3: 「Save」ボタンの動作
- 直前の Test が **同一フォーム値** で成功している場合のみ有効
- `AppConfig` を読み直し (`load_config()`) し、`AIConfig` を再構築して `replace(app_cfg, ai=new_ai)` 後 `save_config()` 実行
- `local.api_key` の YAML 出力ルール:
  - 「Local API Key を保存する」チェックが ON のとき: 入力された api_key をそのまま保存 (空文字なら従来どおりキー省略)
  - チェック OFF のとき: 入力値を保存対象から除外し YAML には書かない (=セッション限り)
- 既存 `save_config()` の atomic write 経路をそのまま使用
- 保存成功時にステータス行へ `Saved to <config path>` 表示

#### F4: agent / AIChatPanel の動的差し替え
- Save 成功直後、TuiApp 経由で AIAgent を再生成し、`AIChatPanel` を差し替える API を新設する
  - 案: `TuiApp.replace_ai_agent(new_agent: AIAgent | None) -> None`
  - `AIChatPanel` 側に `set_agent(agent: AIAgent | None) -> None` を追加し、`self._agent` を差し替えて Input の disabled / placeholder を再設定、RichLog にシステム行 `[dim]AI agent reloaded[/dim]` を追記
- セッション限りの api_key (F3 のチェック OFF) は YAML に出さないが、AIAgent インスタンスには反映する (= 動作はそのセッション中のみ)

#### F5: CLI override との関係
- `--ai-provider` / `--ai-base-url` 起動オプションの値は **そのセッションでの初期 agent 生成にのみ使用**
- AI タブのフォーム初期値は **CLI override を反映しない `AppConfig.ai` の値**を使う (= 編集対象は永続値であることを明確化)
- 補足: 編集中のフォーム上部に `Note: CLI override は UI 編集値より優先されません` の Hint Static を 1 行追加

#### F6: 「Reset」ボタンの動作
- 編集中のフォーム値を **読み込み時 (タブを開いた時点) の `ai_config`** に戻す
- Test 成功フラグもクリアし Save を再 disabled に戻す

#### F7: 未保存編集を破棄して閉じる
- ESC / `?` 再押下 / タブ切替・他要素フォーカスでの閉鎖は **そのまま破棄**
- 確認ダイアログは出さない (UX 簡潔さ優先)
- 次回 AI タブを開くと再度 `ai_config` を初期値として読み込む

#### F8: バリデーション (最低限)
- `base_url`: 空文字不可。Test 押下時に `http(s)://` 始まりであれば許容、形式ミスは Test 失敗としてエラーメッセージで返す
- `model`: 空文字不可 (Test ボタン押下時にチェック)
- `api_key`: 空文字許容 (LM Studio 互換)

### 非機能要件

- **NFR-001 (性能)**: AI タブ初期描画 50ms 以内 (既存目標を踏襲)
- **NFR-002 (UI 非ブロック)**: Test 実行は `@work(thread=True)`
- **NFR-003 (タイムアウト)**: Test の最大待ち時間は 30 秒
- **NFR-004 (秘匿)**: api_key は `password=True` の `Input` で表示マスク。ログ・RichLog・status 行に **生値を出力しない**
- **NFR-005 (後方互換)**: `HelpScreen()` の引数なし生成 / `ai_config=None` 受領を維持
- **NFR-006 (新規依存ゼロ)**: `urllib`, `dataclasses.replace`, 既存 Textual ウィジェットのみで実装

---

## 技術的考慮事項

### 既存システムとの統合
- `AIConfig` は `frozen=True` のため、保存値構築には `dataclasses.replace(app_cfg, ai=new_ai)` を使う
- `AppConfig` を保持しているのは `commands/tui_app.py` の `TuiApp` (要再確認)。HelpScreen に `AppConfig` への参照を渡せるよう `__init__` を拡張する
- `AIChatPanel.set_agent` 新設は既存の `__init__(agent=...)` と矛盾しないキーワード追加で実現
- `TuiApp.replace_ai_agent` は内部で `create_ai_agent()` を再呼び出しして agent 再構築

### 接続テスト (local) の実装ポイント
- `urllib.request.Request(<base_url>/models, headers={"Authorization": f"Bearer {api_key or 'lm-studio'}"})` で GET
- レスポンスステータス 200 以外は失敗。`urllib.error.URLError` / `HTTPError` / `socket.timeout` を拾う
- `base_url` 末尾の `/` ありなしの両方を正規化 (`rstrip("/") + "/models"`)

### 接続テスト (cloud) の実装ポイント
- `create_ai_agent(ai_config=test_ai_config, enabled=True)` で一時 agent を作る
- `agent.chat("ping")` を呼ぶ。`AICallError` で失敗扱い
- env API キー未設定なら `agent is None` → 失敗扱い

### 制約
- 新規依存ゼロ
- `pyproject.toml` 直編集禁止 (CLAUDE.md ルール)

---

## ユーザーインターフェース

### AI タブ最終構造 (案)
```
┌─ AI タブ ─────────────────────────────────────────┐
│  Hint: CLI override は UI 編集値より優先されません │
│                                                    │
│  Provider:  ( ) local  ( ) cloud                   │
│                                                    │
│  Local                                             │
│    Base URL: [ http://localhost:1234/v1         ]  │
│    Model:    [ lmstudio-community/...           ]  │
│    API Key:  [ ••••••••                         ]  │
│    [ ] Local API Key を config.yaml に保存する     │
│                                                    │
│  Cloud                                             │
│    Model:    [ anthropic/claude-sonnet-4        ]  │
│                                                    │
│  ── 直近の通信エラー ──                            │
│  (なし) または timestamp + message                 │
│                                                    │
│  [ Test ]  [ Save (disabled) ]  [ Reset ]          │
│  Status: テスト未実行                              │
│                                                    │
│  Config: ~/.config/aidd-fv/config.yaml             │
└────────────────────────────────────────────────────┘
```

### ユーザーフロー (典型)
1. ユーザー `?` 押下 → HelpScreen 開、AI タブを選択
2. Provider radio・Input を編集
3. `Test` 押下 → `テスト中...` → 30 秒以内に `Test OK: local` 表示
4. `Save` が有効化 → `Save` 押下 → `Saved to <path>` 表示
5. 内部で agent 再生成、AIChatPanel が差し替わり RichLog に `AI agent reloaded` 追記
6. ESC で HelpScreen を閉じ、すぐにチャット入力を再開できる

---

## 疑問点・未解決事項

- [x] 編集 UI は AI タブ内インプレース
- [x] api_key 保存はオプトイン
- [x] テスト方式は local=/models GET, cloud=chat("ping")
- [x] 保存タイミングは Test 成功後のみ
- [x] agent は動的再生成、AIChatPanel に差し替え API 追加
- [x] CLI override はセッション限り、保存は yaml 全反映
- [x] レイアウトは Input フォーム + 3 ボタン
- [x] テストはバックグラウンド + 30 秒タイムアウト
- [x] 未保存閉鎖はそのまま破棄
- [ ] (実装段階で再確認) `TuiApp` における `AppConfig` 保持の有無 / HelpScreen への引き渡し経路

---

*このコンテキストは対話を通じて継続的に更新されています。*
