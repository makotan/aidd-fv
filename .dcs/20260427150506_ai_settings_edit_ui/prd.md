# PRD: HelpScreen AI タブの設定編集 UI

- **作成日**: 2026-04-27
- **最終更新**: 2026-04-27
- **ステータス**: Draft
- **優先度**: Draft (ヒアリング未確定)
- **戻る**: [index.md](./index.md)

---

## 1. エグゼクティブサマリー

### 概要
aidd-fv (Textual TUI) のグローバル `?` キーで開く `HelpScreen` (ModalScreen) の AI タブを、現在の **読み取り専用** から **インプレース編集 UI** へ拡張する。フォームで編集した AI 設定を **接続テスト**（local: `/models` GET、cloud: `agent.chat("ping")`）で検証し、成功時のみ `config.yaml` に **保存**できるようにする。保存時は内部の `AIAgent` を `create_ai_agent()` で再生成し、稼働中の `AIChatPanel` に **動的差し替え**することで、TUI 再起動なしで接続先切替を完結させる。

### 背景と目的
- 既存 `docs/dev/plans/ai-local-llm/plan.md` の MVP では「TUI 内 AI 設定編集 UI」を非対象としており、ユーザーは設定変更のたびに `~/.config/aidd-fv/config.yaml` を手動編集 → TUI 再起動を強いられる。
- LM Studio などローカル LLM の接続調整は試行錯誤を伴うため、その場でテスト・保存・反映できるサイクルが必要。
- 既存の `HelpScreen` AI タブには Provider/Model/Base URL/直近通信エラーなどがすでに描画されており、この場をフォーム化することが最も自然な拡張点。

### 期待される成果
1. ユーザーが TUI を起動したまま AI 接続設定を編集・テスト・保存できる (再起動不要)。
2. 接続テスト未通過の設定が `config.yaml` に書き込まれない (Test 成功後のみ Save 有効)。
3. `api_key` の YAML 平文保存はオプトインに限定し、デフォルトでは秘匿が維持される。

---

## 2. ユーザーストーリー

- **As a** aidd-fv ユーザー (LM Studio やクラウド LLM を切り替えながら使う開発者)
- **I want to** TUI を起動したまま `?` 画面の AI タブで provider / base_url / model / api_key を編集し、接続テストして `config.yaml` に保存
- **So that** ターミナルから出ずに AI チャット機能の接続先を試行錯誤して整え、Save 直後にチャットを再開できる

---

## 3. 機能要件

### 3.1 MVP 範囲

#### F1: AI タブのインプレース編集 UI
- **説明**: `src/aidd_fv/commands/widgets/help_screen.py` の AI タブ (`#help-tab-ai`) の表示領域をフォームに差し替える。フォーム要素 (上から順):
  1. Hint Static: `Note: CLI override は UI 編集値より優先されません` (1 行)
  2. Provider: `RadioSet` (radio: `local` / `cloud`)
  3. Local Base URL: `Input(value=ai_config.local.base_url, id="ai-form-local-base-url")`
  4. Local Model: `Input(value=ai_config.local.model, id="ai-form-local-model")`
  5. Local API Key: `Input(value=ai_config.local.api_key, password=True, id="ai-form-local-api-key")`
  6. Local API Key を保存する: `Checkbox(value=False, id="ai-form-save-api-key")` (オプトイン)
  7. **Cloud Model: 表示のみの `Label` (編集対象外)**
  8. 下部に `[Test] [Save] [Reset]` ボタン (`Horizontal` レイアウト)
  9. ボタンの下にステータス行 (`Static`, id=`ai-form-status`) を 1 行配置
- 直近の通信エラー欄 / Config パス欄は既存どおり末尾に維持。
- **受け入れ基準**:
  - [ ] AI タブを開くと `ai_config` の値で各 Input/RadioSet/Checkbox が初期化される
  - [ ] Cloud Model は `Label` で表示され、編集 UI ではない
  - [ ] Hint Static が常に表示される
  - [ ] 初期状態の Save ボタンは `disabled=True`
  - [ ] `ai_config=None` でも UI が壊れずに既定値 (`AIConfig()` 相当) で描画される
- **優先度**: Must
- **見積もり**: M

#### F2: Test ボタンの動作
- **説明**: フォーム値で接続テストを実行する。`@work(thread=True)` + 30 秒タイムアウト。
  - provider=`local`: `urllib.request.urlopen(<base_url>.rstrip("/") + "/models", timeout=30)` を GET。HTTP 200 で成功。`urllib.error.URLError` / `HTTPError` / `socket.timeout` / その他例外は失敗。
  - provider=`cloud`: 一時 `AIAgent` を `create_ai_agent(test_ai_config, enabled=True)` で生成し `agent.chat("ping")` を試行。例外が出ず文字列が返れば成功。
  - 実行中はボタン群を `disabled=True`、ステータス行に `テスト中...`。
  - 結果はステータス行へ `Test OK: <provider>` または `Test failed: <短いメッセージ>`。
  - 成功した場合のみ Save ボタンを `disabled=False`。
  - フォーム値が変更されたら **再度テスト必須** (Save を再 disabled)。
- **受け入れ基準**:
  - [ ] provider=local 時は `urllib.request.urlopen` が呼ばれ、200 で成功扱い
  - [ ] provider=local の `base_url` 末尾 `/` の有無に関わらず `/models` 1 つだけが連結される
  - [ ] provider=cloud 時は `create_ai_agent()` で一時 agent 生成 → `chat("ping")` が呼ばれる
  - [ ] provider=cloud かつ env API キー未設定 (`create_ai_agent` が `None` を返す) は Test 失敗扱いで Save 不可
  - [ ] 30 秒以内に応答が返らない場合はステータス行に `Test failed: timeout` を出して Save は無効のまま
  - [ ] テスト中はボタン群が `disabled=True` で、UI が他操作にブロックされない
  - [ ] `api_key` の生値はステータス行・ログ・notify に出ない
- **優先度**: Must
- **見積もり**: M

#### F3: Save ボタンの動作
- **説明**: 直前の Test が **同一フォーム値** で成功している場合のみ有効。`load_config()` で現在値を読み直し、フォーム値から `AIConfig` を再構築し `dataclasses.replace(app_cfg, ai=new_ai)` 後 `save_config()` を呼ぶ。
  - `local.api_key` の YAML 出力ルール:
    - 「Local API Key を保存する」チェック ON: 入力値をそのまま保存 (空文字なら `save_config` 既存仕様で `api_key` キー省略)。
    - チェック OFF: 入力値を YAML から除外 (= フォームで保持していた値で `AIConfig` を作るが、Save 時のみ空文字に置換して `save_config` に渡し、YAML 上は `api_key` キー省略)。
  - `save_config()` の atomic write 経路をそのまま利用。
  - 保存成功でステータス行に `Saved to <config_path>`。
- **受け入れ基準**:
  - [ ] Test 成功直後のフォーム値そのままで Save → `save_config` 1 回呼出
  - [ ] チェック ON で空でない `api_key` 入力 → YAML 上 `ai.local.api_key` が出力される
  - [ ] チェック OFF で空でない `api_key` 入力 → YAML 上 `ai.local.api_key` キーは省略 (空文字でも省略)
  - [ ] `AppConfig` の `version` / `tree_width` / `right_width` / `right_visible` / `theme` は保存時に保持される (= AI 以外の値を破壊しない)
  - [ ] Test 後にフォームを編集すると Save が再 disabled になる
- **優先度**: Must
- **見積もり**: M

#### F4: agent / AIChatPanel の動的差し替え
- **説明**: Save 成功直後、`TuiApp.replace_ai_agent()` (新設) で AIAgent を再生成し、`AIChatPanel.set_agent()` (新設) で差し替える。
  - 再生成は **Save に使った最新フォーム値ベースの `AIConfig`** を使う (CLI override は適用しない)。
  - チェック OFF のセッション限り `api_key` も AIAgent には反映する (= そのセッション中のみ動作する)。
  - 差し替え後 RichLog にシステム行 `[dim]AI agent reloaded[/dim]` を追記。
  - `_agent` 差し替え時は Input の `disabled` / `placeholder` を再設定する (`agent is None` なら disabled & "AI disabled" placeholder、ありなら enabled & "Ask the AI...")。
- **受け入れ基準**:
  - [ ] Save 後、`TuiApp._agent` が新しいインスタンスに差し替わる
  - [ ] `AIChatPanel.set_agent` が呼ばれ、内部 `_agent` が更新される
  - [ ] 差し替え後の RichLog 末尾行が `AI agent reloaded`
  - [ ] cloud 切替時に env キーが無く `create_ai_agent()` が `None` を返す場合は `set_agent(None)` で disabled モードへ遷移
  - [ ] 差し替えは UI スレッド (メインスレッド) で行う
- **優先度**: Must
- **見積もり**: M

#### F5: CLI override との関係
- **説明**: `--ai-provider` / `--ai-base-url` 起動オプションは **そのセッションでの初期 agent 生成にのみ使用**する。AI タブのフォーム初期値は **CLI override を反映しない `AppConfig.ai` の値** (= `TuiApp._ai_config`) を使う。フォーム上部に Hint Static `Note: CLI override は UI 編集値より優先されません` を出して挙動を明示する。
- **受け入れ基準**:
  - [ ] `--ai-provider cloud` で起動しても、フォーム初期値 `Provider` は `AppConfig.ai.provider` (CLI 反映前) を表示
  - [ ] Hint Static が常に AI タブの上部に表示される
  - [ ] Save 後の agent 再生成では CLI override を渡さない (= 純粋に編集値で再生成)
- **優先度**: Should
- **見積もり**: S

#### F6: Reset ボタンの動作
- **説明**: 編集中フォーム値を、AI タブを開いた時点の `ai_config` に戻す。Test 成功フラグもクリアし Save を再 disabled。
- **受け入れ基準**:
  - [ ] Reset 押下で各 Input / RadioSet / Checkbox がタブ初期値へ戻る
  - [ ] Reset 後の Save は disabled
  - [ ] ステータス行が `テスト未実行` 等の中立状態へ戻る
- **優先度**: Should
- **見積もり**: S

#### F7: 未保存編集の閉鎖はそのまま破棄
- **説明**: ESC / `?` 再押下 / タブ切替・他要素フォーカスでの閉鎖はそのまま破棄。確認ダイアログなし。次回 AI タブを開くと再度 `ai_config` を初期値として読み込む。
- **受け入れ基準**:
  - [ ] HelpScreen を ESC で閉じても `ai_config` / `config.yaml` は変更されない
  - [ ] 再度 `?` で開くと最後に保存された `ai_config` (or 初期値) が表示される
- **優先度**: Must
- **見積もり**: XS

#### F8: バリデーション (最低限)
- **説明**: Test 押下時にフォーム値を検査して、不正なら Test 失敗扱いでステータス行にメッセージ表示。
  - `base_url`: 空文字不可。`http://` または `https://` で始まること。
  - `model`: 空文字不可 (provider に応じて local.model / cloud.model のいずれか)。
  - `api_key`: 空文字許容 (LM Studio 互換)。
- **受け入れ基準**:
  - [ ] `base_url` が空文字のまま Test → `Test failed: base_url is empty`
  - [ ] `base_url` が `ftp://...` 等 → `Test failed: base_url must start with http(s)://`
  - [ ] `model` が空文字のまま Test → `Test failed: model is empty`
  - [ ] バリデーション失敗時は `urllib`/`agent.chat` を呼ばずに即座に失敗を返す
- **優先度**: Must
- **見積もり**: S

### 3.2 除外する機能 (MVP 非対象)

- Cloud Model の編集 UI (表示のみ。F1 から「Cloud Model: Input」を意図的に除外)
- 並列呼出、自動フォールバック、会話履歴永続化
- API キーの暗号化保存 (オプトインの平文保存のみ対応)
- Schema migration (`AppConfig.version` は `1` のまま)
- 複数プロファイル / プロファイル切替 UI
- Test 成功時の `last_error` 自動クリア (既存 `_HermesAdapter._last_error` は触らない)

### 3.3 フェーズ 2 候補

- Cloud Model の編集 UI 化
- 設定変更履歴 (前回値ロールバック)
- 接続テストのキャンセルボタン (30 秒待ちを早期中断)
- API キーの OS 資格情報ストア連携

---

## 4. 非機能要件

- **パフォーマンス**: AI タブ初期描画 50ms 以内 (既存目標踏襲)。
- **セキュリティ**: `api_key` は `password=True` の `Input` で表示マスク。ログ・RichLog・status 行・notify に **生値を出力しない**。Test 失敗メッセージにも api_key を含めない。
- **可用性**: Test は `@work(thread=True)` で UI 非ブロック。最大 30 秒で必ず応答 or タイムアウト失敗。
- **保守性**: 新規依存ゼロ。`urllib`, `dataclasses.replace`, 既存 Textual ウィジェットのみで実装。
- **後方互換**: `HelpScreen()` / `HelpScreen(current_pane)` の引数なし生成と `ai_config=None` 受領を維持。

| ID | 要件 |
| --- | --- |
| NFR-001 | AI タブ初期描画は 50ms 以内 |
| NFR-002 | Test 実行は `@work(thread=True)` で UI 非ブロック |
| NFR-003 | Test 最大待ち時間は 30 秒 (`urlopen(timeout=30)` / `Future.result(timeout=30)`) |
| NFR-004 | `api_key` の生値を表示・ログ・notify・status 行に露出しない |
| NFR-005 | `HelpScreen` 引数なし生成と既存テスト互換を維持 |
| NFR-006 | 新規依存ゼロ (Python 標準 `urllib` と既存 Textual / hermes-agent のみ) |

---

## 5. 技術仕様

### 5.1 アーキテクチャ (現状からの変更箇所)

```
src/aidd_fv/commands/tui.py
  ├ load_config() → cfg.ai を取得
  ├ create_ai_agent(cfg.ai, enabled, provider_override, base_url_override, ...)
  └ TuiApp(ai_config=cfg.ai, config_path=get_config_path())  ★既存
            │
            ▼
src/aidd_fv/commands/tui_app.py
  ├ self._ai_config: AIConfig | None
  ├ self._config_path: Path | None
  ├ action_show_help()
  │    └ HelpScreen(current_pane, agent, ai_config, config_path,
  │                 app_config=self._loaded_cfg)  ★追加引数
  └ replace_ai_agent() -> None     ★新設
       ├ 最新 self._ai_config から create_ai_agent() で再生成
       ├ self._agent = new_agent
       └ AIChatPanel.set_agent(new_agent)
            │
            ▼
src/aidd_fv/commands/widgets/help_screen.py
  ├ __init__(..., app_config: AppConfig | None = None)   ★追加 (後方互換)
  ├ AI タブを Static/Label → Input/RadioSet/Checkbox/Button フォームへ
  ├ on_button_pressed(Test|Save|Reset)
  ├ @work(thread=True) で urllib or agent.chat("ping")
  └ Save 成功時に self.app.replace_ai_agent() を呼ぶ
            │
            ▼
src/aidd_fv/commands/widgets/ai_chat_panel.py
  └ set_agent(agent: AIAgent | None) -> None             ★新設
       ├ self._agent = agent
       ├ Input.disabled / placeholder を再設定
       └ RichLog に [dim]AI agent reloaded[/dim] を追記
            │
            ▼
src/aidd_fv/services/ai_agent.py
  └ create_ai_agent() を再呼出 (差分なし)
            │
            ▼
src/aidd_fv/services/config.py
  └ save_config(replace(app_cfg, ai=new_ai)) (差分なし、既存仕様で api_key 空省略)
```

### 5.2 データモデル

- `AIConfig` / `AILocalConfig` / `AICloudConfig` / `AppConfig` の **構造変更なし**。
- YAML スキーマも `version: 1` のまま (`save_config()` 既存実装をそのまま利用)。
- フォーム保持のためのトランジェントな状態 (Test 成功フラグ・初期値スナップショット) は `HelpScreen` インスタンス内のローカル属性 (`self._initial_ai_config: AIConfig`, `self._test_ok_for_values: tuple | None`) に閉じ込める。

### 5.3 内部 API (新設・変更点)

#### `src/aidd_fv/commands/widgets/ai_chat_panel.py`

```python
class AIChatPanel(Widget):
    def set_agent(self, agent: AIAgent | None) -> None:
        """新設。`self._agent` を差し替え、Input の disabled / placeholder を再設定し、
        RichLog に [dim]AI agent reloaded[/dim] を追記する。メインスレッドから呼ぶこと。"""
```

#### `src/aidd_fv/commands/tui_app.py`

```python
class TuiApp(App[None]):
    def replace_ai_agent(self) -> None:
        """新設。self._ai_config から create_ai_agent() で再生成し、
        self._agent を更新、AIChatPanel.set_agent() を呼ぶ。"""
```

- `TuiApp.action_show_help()` から `HelpScreen` 生成時に `app_config=self._loaded_cfg` を追加で渡す (Save 時に AI 以外のフィールドを保持するため)。

#### `src/aidd_fv/commands/widgets/help_screen.py`

```python
class HelpScreen(ModalScreen[None]):
    def __init__(
        self,
        current_pane: Widget | None = None,
        *,
        agent: AIAgent | None = None,
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
        app_config: AppConfig | None = None,   # ★新設 (後方互換のため None 許容)
    ) -> None: ...
```

- `app_config` を保持しておき、Save 時に `dataclasses.replace(app_config, ai=new_ai)` を構築する。`app_config is None` のときは `load_config()` で読み直すフォールバック経路を併設する (テスト容易性のため後者がデフォルト動作)。

### 5.4 UI/UX 設計

#### AI タブ最終構造 (フォーム化後)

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
│    Model:     anthropic/claude-sonnet-4   (表示のみ)│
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

#### ユーザーフロー (典型)

1. ユーザー `?` 押下 → HelpScreen 開、AI タブを選択
2. Provider radio・Input を編集
3. `Test` 押下 → ステータスが `テスト中...` → 30 秒以内に `Test OK: local` 表示
4. `Save` が有効化 → `Save` 押下 → `Saved to <path>` 表示
5. 内部で agent 再生成、`AIChatPanel` が差し替わり RichLog に `AI agent reloaded` 追記
6. ESC で HelpScreen を閉じ、すぐにチャット入力を再開できる

### 5.5 接続テスト実装メモ

- **local テスト**:
  - `url = base_url.rstrip("/") + "/models"` で末尾スラッシュ揺れを正規化。
  - `req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key or 'lm-studio'}"})`。
  - `urllib.request.urlopen(req, timeout=30)` を `@work(thread=True)` 内で同期呼出。
  - レスポンスステータス 200 以外は失敗。`urllib.error.HTTPError` / `URLError` / `socket.timeout` / `ValueError` (URL 形式不正) を捕捉して短いメッセージへ整形。
- **cloud テスト**:
  - フォーム値で `temp_ai = AIConfig(provider="cloud", local=..., cloud=AICloudConfig(model=ai_config.cloud.model))` を構築 (cloud.model は表示のみのため初期値そのまま使用)。
  - `agent = create_ai_agent(temp_ai, enabled=True)`。`agent is None` (env キー無し / hermes ImportError) なら失敗扱い `Test failed: API key not set or hermes unavailable`。
  - `agent.chat("ping")` を呼び、`AICallError` / その他例外で失敗。`Future.result(timeout=30)` でタイムアウト保証。

---

## 6. 実装計画 (タスク分解)

### フェーズ 1: 基盤
- `src/aidd_fv/commands/widgets/ai_chat_panel.py` に `set_agent(agent: AIAgent | None) -> None` を追加。
- `src/aidd_fv/commands/tui_app.py` に `replace_ai_agent() -> None` を追加。Save 後の経路で利用。
- `src/aidd_fv/commands/tui_app.py` の `action_show_help` から `HelpScreen` へ `app_config=self._loaded_cfg` を引き渡す経路を整備。
- `src/aidd_fv/commands/widgets/help_screen.py` の `__init__` に `app_config: AppConfig | None = None` を追加 (後方互換)。

### フェーズ 2: AI タブ UI 拡張
- `_render_ai_tab` を再構成し、Static/Label ベースの表示から `Input` / `RadioSet` / `Checkbox` / `Button` のフォーム + ステータス行へ差し替え。
- フォーム初期値スナップショットを `self._initial_ai_config` に保持。
- `on_input_changed` / `on_radio_set_changed` / `on_checkbox_changed` で「Test 成功フラグをクリア → Save を disabled」する状態遷移を実装。

### フェーズ 3: テスト機能
- `@work(thread=True)` で `_run_connection_test` を実装。
  - provider=local: `urllib.request.urlopen(...)` GET、200 で OK。
  - provider=cloud: `create_ai_agent(temp_ai_config)` → `chat("ping")`。
- 30 秒タイムアウト・ボタン disabled 化・ステータス行更新・成功時のみ Save 有効化。
- バリデーション (F8) を Test ハンドラ先頭で実施。

### フェーズ 4: 保存機能
- Save ハンドラ:
  - `AIConfig` を新値で構築 (`api_key` は Checkbox に応じて分岐)。
  - `app_config` をベースに `dataclasses.replace(app_config, ai=new_ai)` し `save_config()`。
  - 成功時に `self.app.replace_ai_agent()` を呼ぶ。
  - ステータス行に `Saved to <config_path>`。
- Reset ハンドラ: スナップショットの `_initial_ai_config` をフォームへ書き戻し、Save を再 disabled。

### フェーズ 5: テスト / Lint / Format
- `tests/test_help_screen.py` / `tests/test_ai_chat_panel.py` / `tests/test_tui_app_help.py` に新規ケース追加。
- `uv run pytest` 全 pass を確認。
- `uv run ruff check .` / `uv run ruff format --check .` を pass。

---

## 7. テスト戦略

### 単体テスト
- `AIConfig` 変換: フォーム値 (provider/base_url/model/api_key/save_api_key) → `AIConfig` 構築の純関数化と検証。
- `urllib.request.urlopen` モックによる local テストの 200/404/timeout/URLError 分岐確認。
- `save_config` 分岐: 「Save API Key」ON/OFF で YAML 出力に `api_key` が出る/出ないを `tmp_path` 経由でラウンドトリップ検証。
- `AIChatPanel.set_agent` 単体: `agent=None` → Input disabled、`agent=実体` → enabled、RichLog に `AI agent reloaded` が追記される。
- `HelpScreen.__init__(app_config=None)` の後方互換 (既存 `tests/test_help_screen.py` グリーン維持)。

### 統合テスト
- `HelpScreen` を仮 `ai_config` / 仮 `app_config` で push し、Test ボタン押下 → `urlopen` モックが呼ばれ、Save が enabled になる流れを `Pilot` で検証。
- Save 押下 → `save_config` が `tmp_path` に書かれ、`TuiApp.replace_ai_agent` が呼ばれ、`AIChatPanel._agent` が差し替わることを検証。
- cloud 経路: env API キー未設定で Test 失敗 → Save は disabled のままを検証。

### E2E (手動)
- LM Studio を立ち上げて実際に `/v1/models` を返す状態で Test → Save → 直後にチャット送信が新 agent で動作することを目視確認。

---

## 8. リスクと対策

| リスク | 影響 | 対策 |
| --- | --- | --- |
| `api_key` を YAML に平文保存 | 漏洩リスク | オプトイン Checkbox + ドキュメント注記。デフォルト OFF。 |
| cloud のテストでトークン消費 | コスト | プロンプト文字列を `"ping"` に固定、テストは最大 1 回。連打防止のため Test 中はボタン disabled。 |
| 動的 agent 差し替えで状態不整合 | UI 例外・履歴喪失 | `set_agent` はメインスレッドで呼ぶ。進行中 worker は **古い `self._agent` を参照したまま走り切る** 設計とし、差し替えは worker 完了後に観測される (新規 worker から新 agent)。 |
| 30 秒タイムアウト中の UI 操作 | フリーズ感 | ボタン全 `disabled=True`、ステータス `テスト中...` を出して可視化。`@work(thread=True)` で UI スレッドはブロックしない。 |
| `HelpScreen` への `AppConfig` 注入経路の変更で既存呼び出し破壊 | 既存テスト落ち | `app_config: AppConfig | None = None` を **キーワード専用 + デフォルト None** で導入。`None` のときは `load_config()` で自前ロードするフォールバックを併設。 |
| `urlopen` がプロキシ経由で延々と待つ | 30 秒以上ブロック | `urlopen(timeout=30)` 必須化 + worker 側でも `Future.result(timeout=30)` で二重ガード。 |

---

## 9. 依存関係と前提条件

- 新規依存ゼロ (`uv add` 実行なし)。Python 標準 `urllib.request` / `urllib.error` / `socket` / `concurrent.futures` を利用。
- 既存 `hermes-agent` (`run_agent.AIAgent`) が cloud テストで再利用される (`create_ai_agent()` 経由)。
- 既存 `src/aidd_fv/services/config.py` の `save_config()` atomic write 経路に依存。
- 既存 `src/aidd_fv/services/ai_agent.py` の `create_ai_agent()` シグネチャに依存 (`provider_override` / `base_url_override` を **Save 後の再生成では使わない** ことを実装ルールとする)。
- `pyproject.toml` 直編集は禁止 (`CLAUDE.md`)。

---

## 10. 成功の指標

### 定量
- AI タブ初期描画 50ms 以内 (既存 NFR を維持、計測は Pilot ベンチで簡易確認)。
- Test 押下後 30 秒以内に必ずステータス行が成功 or 失敗で更新される。
- 既存テスト全 pass + 新規テスト 5 件以上追加 (set_agent / replace_ai_agent / form 初期化 / Save YAML / cloud 失敗パス)。

### 定性
- ユーザーが TUI を起動し直さずに、設定変更 → テスト → 保存 → チャット再開を 1 サイクルで完結できる。
- API キーが UI / ログに露出しないことが目視確認できる。

---

## 11. リリース計画

- 1 コミット 1 PR で完結させる。
- 後方互換のためフラグ不要 (`HelpScreen` / `TuiApp` / `AIChatPanel` の追加引数・新設メソッドはすべて opt-in / デフォルト None)。
- Plan: `docs/dev/plans/ai-local-llm/plan.md` の MVP 非対象項目「TUI 内 AI 設定編集 UI」を本 PRD で解消する位置付け。

---

## 12. 関連ドキュメント

- 会話履歴: [conversation.md](./conversation.md)
- コンテキスト: [context.md](./context.md)
- 上流 Plan: `docs/dev/plans/ai-local-llm/plan.md`
- 上流 PRD: `.dcs/20260427133544_ai_feature_local_llm/prd.md`
- 関連実装:
  - `src/aidd_fv/services/config.py` (`AIConfig` / `AppConfig` / `load_config` / `save_config`)
  - `src/aidd_fv/services/ai_agent.py` (`AIAgent` Protocol / `create_ai_agent` / `_HermesAdapter`)
  - `src/aidd_fv/commands/widgets/help_screen.py` (現 AI タブ描画)
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py` (`set_agent` 追加対象)
  - `src/aidd_fv/commands/tui_app.py` (`replace_ai_agent` 追加対象 / `action_show_help` 拡張)
  - `src/aidd_fv/commands/tui.py` (CLI override 経路、変更なし)

---

## 13. 変更履歴

| バージョン | 日付 | 変更内容 |
| --- | --- | --- |
| 1.0 | 2026-04-27 | 初版作成 (ラバーダックセッション 20260427150506_ai_settings_edit_ui の確定要件を反映) |
