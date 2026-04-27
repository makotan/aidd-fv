# PRD: aidd-fv AI 機能拡張（ローカル LLM 優先 + クラウド LLM 対応）

**作成日**: 2026-04-27
**ステータス**: Draft
**優先度**: 中（exploratory）
**ベースディレクトリ**: `.dcs/20260427133544_ai_feature_local_llm`

[← インデックスに戻る](./index.md)

---

## 1. エグゼクティブサマリー

`aidd-fv tui` は既に右下ペイン (`AIChatPanel`) で hermes-agent 経由のクラウド LLM チャットを提供している。本 PRD はこの既存機能を拡張し、

- **ローカル LLM (LM Studio, OpenAI 互換 API) を最優先プロバイダ**として接続できるようにする
- 既存のクラウド LLM (Anthropic / OpenAI / OpenRouter) も従来どおり選択可能にする
- プロバイダ・モデル・接続情報を `config.yaml` の `ai` セクションに永続化する
- `HelpScreen` の `TabbedContent` に「AI」タブを追加し、現在の設定値と直近の通信エラーを可視化する
- MVP は AI チャットの安定動作と通信エラー把握を最優先とする

ことを目的とする。新規依存はゼロ（hermes-agent と pyyaml で完結）。既存テスト群は維持する。

---

## 2. ユーザーストーリー

### US-1: ローカル LLM 優先利用
> **As a** aidd-fv ユーザー（開発者）
> **I want to** ローカル LLM (LM Studio) を既定で使い、必要に応じてクラウド LLM に切替できる
> **So that** トークン課金を気にせずチャットでき、機密コードが社外に出ず、オフラインでも AI 補助を受けられる

### US-2: 設定値の可視化
> **As a** aidd-fv ユーザー
> **I want to** 現在のプロバイダ・モデル・base_url・API キー状態を `?` キーから即座に確認したい
> **So that** どの LLM と話しているかを TUI 内で把握でき、別ターミナルで `cat config.yaml` する必要がない

### US-3: 通信エラーの即時把握
> **As a** aidd-fv ユーザー
> **I want to** AI チャットが応答しないとき、その原因（LM Studio 未起動、API キー不足、モデル名誤り等）を Help 画面から把握したい
> **So that** 設定ミスを自力でデバッグでき、AI 機能の信頼性が損なわれない

### US-4: 起動時オーバーライド
> **As a** aidd-fv ユーザー
> **I want to** CLI オプションで provider と model を一時的に上書きしたい
> **So that** config.yaml を書き換えずに別プロバイダを試行できる

---

## 3. 機能要件

### 3.1 MVP 範囲

| ID | 機能 | 概要 | 優先度 |
|------|------|------|--------|
| FR-01 | AIConfig dataclass | `provider` / `local` / `cloud` を保持する frozen dataclass を `services/config.py` に追加 | 高 |
| FR-02 | AppConfig.ai 拡張 | `AppConfig` に `ai: AIConfig \| None` を追加。後方互換（キー欠落時は既定 AIConfig）を維持 | 高 |
| FR-03 | YAML I/O 拡張 | `load_config` / `save_config` で `ai` セクションを読み書き。型不正は警告 + 既定値 | 高 |
| FR-04 | AIAgent.last_error | `AIAgent` Protocol に `last_error: AIErrorInfo \| None` を追加。直近 `chat()` 失敗を保持 | 高 |
| FR-05 | create_ai_agent 拡張 | `provider`, `base_url`, `api_key`, `model` を引数で受ける。LM Studio (空 API キー) 経路を追加 | 高 |
| FR-06 | 起動時エラー保持 | hermes-agent 生成失敗時も `agent=None` ではなく「エラー保持型 AIAgent」を返し、AI タブで原因を表示 | 高 |
| FR-07 | HelpScreen AI タブ | `TabbedContent` に `TabPane("AI", id="help-tab-ai")` を追加。設定値・最終エラーを表示 | 高 |
| FR-08 | CLI オプション追加 | `tui` に `--ai-provider local\|cloud` と `--ai-base-url` を追加。未指定なら config.yaml 値を使用 | 中 |
| FR-09 | AIChatPanel 軽微改修 | `agent.last_error` がある場合、起動時に短縮表示 | 中 |

### 3.2 除外（MVP 対象外）

- **TUI 内インライン設定編集**: MVP では config.yaml の直編集で運用
- **API キーの YAML 保存推奨**: デフォルトは環境変数優先。ローカル時のみ空文字を許容
- **複数 LLM の並列呼出 / 自動フォールバック**
- **会話履歴の永続化**（既存どおり in-memory）
- **hermes-agent のツール実行解禁**（terminal は引き続き disabled）

### 3.3 フェーズ 2 以降

| フェーズ | 内容 |
|----------|------|
| 2 | TUI 内 AI 設定編集 UI（HelpScreen の AI タブを編集可能化、保存後に hot reload） |
| 2 | プロバイダ別の最終エラー履歴（直近 N 件）と再試行ボタン |
| 3 | hermes-agent ツール実行（file 編集、外部コマンド）の段階的解禁 |
| 3 | コンテキストファイル / メモリ機能の活用 |
| 3 | プロバイダ自動フォールバック（local 失敗時に cloud） |

---

## 4. 非機能要件

### 4.1 パフォーマンス
- AI チャット呼び出しは既存 `@work(thread=True)` を継承し UI ブロックなし（NFR-002 継承）
- HelpScreen 開放時の AI タブ描画は同期処理で 50ms 以内（設定値読み出しのみ）
- 起動時の `create_ai_agent` は接続確認を行わない（軽量起動・初回 chat で初めて通信）

### 4.2 セキュリティ
- API キーは config.yaml に**保存しない方針**をデフォルトとし、環境変数優先
- `local.api_key` は空文字を許容（LM Studio 想定）
- `cloud.api_key` フィールドは設けない（`ANTHROPIC_API_KEY` 等の env のみ）
- HelpScreen の AI タブで API キー値を生表示しない（`(set)` / `(missing)` のみ）

### 4.3 可用性
- hermes-agent import 失敗、ローカルサーバ未起動、API キー未設定のいずれでも起動を止めない
- いずれの失敗ケースも `last_error` 経路で AI タブに表示
- config.yaml の `ai` セクション欠落・型不正でも警告 + 既定値で起動継続

### 4.4 保守性
- 既存テスト（`tests/test_ai_chat_panel.py` / `tests/test_help_screen.py` / `tests/test_config_*.py`）を壊さない
- `AIAgent` Protocol への追加メソッドは property（`last_error`）のみで、既存実装が壊れない
- `AppConfig` への追加フィールドは `ai: AIConfig | None = None` のデフォルト付きで、既存コンストラクタ呼び出しを破壊しない
- ruff / pytest が通ること
- 行長 88 文字、型ヒント必須、絶対インポートを徹底（CLAUDE.md 準拠）

---

## 5. 技術仕様

### 5.1 アーキテクチャ概要

```
┌──────────────────────────────────────────────────────────┐
│ commands/tui.py                                          │
│   - --ai-provider / --ai-base-url 受領                    │
│   - load_config() で AppConfig.ai を取得                  │
│   - create_ai_agent(ai_cfg, override) を呼ぶ              │
└──────────────────┬───────────────────────────────────────┘
                   │
       ┌───────────▼─────────────┐
       │ services/ai_agent.py    │
       │   create_ai_agent()     │
       │   _HermesAdapter        │  ← _last_error 保持
       │     last_error 公開     │
       └───────────┬─────────────┘
                   │
       ┌───────────▼─────────────┐
       │ run_agent.AIAgent       │
       │   base_url / api_key /  │
       │   provider / model      │
       └─────────────────────────┘

┌──────────────────────────────────────────────────────────┐
│ commands/widgets/help_screen.py                          │
│   TabbedContent                                          │
│     ├─ "Shortcuts" (既存)                                │
│     └─ "AI" (新規)  ← agent.last_error を表示            │
└──────────────────────────────────────────────────────────┘
```

### 5.2 データモデル: AppConfig 拡張

`src/aidd_fv/services/config.py` に以下を追加。

```python
@dataclass(frozen=True)
class AILocalConfig:
    base_url: str = "http://localhost:1234/v1"
    model: str = "lmstudio-community/Llama-3.2-3B-Instruct"
    api_key: str = ""  # LM Studio はデフォルト不要

@dataclass(frozen=True)
class AICloudConfig:
    model: str = "anthropic/claude-sonnet-4"

@dataclass(frozen=True)
class AIConfig:
    provider: str = "local"  # "local" | "cloud"
    local: AILocalConfig = AILocalConfig()
    cloud: AICloudConfig = AICloudConfig()

@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None
    ai: AIConfig | None = None  # ← 追加（None = 既定 AIConfig 相当）
```

YAML スキーマ:

```yaml
version: 1
panes:
  tree_width: 30
  right_width: 40
  right_visible: true
theme: "dark"
ai:                                # 新規追加（欠落時は既定値で起動）
  provider: "local"                # "local" | "cloud"
  local:
    base_url: "http://localhost:1234/v1"
    model: "lmstudio-community/Llama-3.2-3B-Instruct"
    api_key: ""
  cloud:
    model: "anthropic/claude-sonnet-4"
```

### 5.3 API: AIAgent Protocol 拡張

`src/aidd_fv/services/ai_agent.py`。

```python
@dataclass
class AIErrorInfo:
    """直近の通信エラー情報."""
    message: str
    timestamp: str  # ISO 8601 文字列

class AIAgent(Protocol):
    def chat(self, message: str, *, ...) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def history(self) -> list[ChatTurn]: ...

    @property
    def provider(self) -> str: ...      # "local" | "cloud"

    @property
    def base_url(self) -> str | None: ...

    @property
    def last_error(self) -> AIErrorInfo | None: ...
```

`create_ai_agent` シグネチャ:

```python
def create_ai_agent(
    ai_config: AIConfig | None = None,
    *,
    enabled: bool = True,
    provider_override: str | None = None,    # CLI --ai-provider
    base_url_override: str | None = None,    # CLI --ai-base-url
    model_override: str | None = None,       # CLI --model
) -> AIAgent | None: ...
```

挙動:
- `enabled=False` → `None`
- 起動時の致命的失敗（hermes-agent ImportError 等）→ `last_error` を保持した「エラー保持アダプタ」を返す（chat 不能だが last_error 公開可能）
- ただし MVP では `None` 返却を維持し、AI タブ表示は `agent` が `None` の場合の代替パス（`config + 起動時警告`）として実装してもよい（実装容易性優先）

### 5.4 UI: HelpScreen「AI」タブ

`src/aidd_fv/commands/widgets/help_screen.py` 拡張。

```
┌─ AI 設定 ─────────────────────────────────────────────┐
│ Provider:    local                                    │
│ Model:       lmstudio-community/Llama-3.2-3B-Instruct │
│ Base URL:    http://localhost:1234/v1                 │
│ API Key:     (not required for local)                 │
│                                                       │
│ Cloud (待機):                                         │
│   Model:       anthropic/claude-sonnet-4              │
│   API Key:     ANTHROPIC_API_KEY (set)                │
│                                                       │
│ ── 直近の通信エラー ──                                │
│ 2026-04-27T13:42:15 [red]                             │
│ Connection refused: http://localhost:1234/v1          │
│                                                       │
│ Config: ~/.config/aidd-fv/config.yaml                 │
└───────────────────────────────────────────────────────┘
```

実装ポイント:
- `HelpScreen.__init__` に `agent: AIAgent | None`, `ai_config: AIConfig | None`, `config_path: Path | None` を追加（全てオプショナルでデフォルト None、既存テストに影響しない）
- `compose()` に `with TabPane("AI", id="help-tab-ai"):` を追加
- `agent is None` のときは「AI 無効」と起動時失敗理由を表示
- `agent.last_error is None` のときは「(なし)」表示
- API キー値は表示せず、`(set)` / `(missing)` のみ

---

## 6. 実装計画

### フェーズ A（MVP）: 約 3〜5 日

#### TASK-A1: `AIConfig` dataclass の追加
- a) 変更ファイル: `src/aidd_fv/services/config.py`
- b) 内容: `AILocalConfig`, `AICloudConfig`, `AIConfig` (全て frozen dataclass) を追加。`AppConfig.ai: AIConfig | None = None` を末尾フィールドとして追加
- c) 依存タスク: なし

#### TASK-A2: `load_config` / `save_config` の `ai` セクション対応
- a) 変更ファイル: `src/aidd_fv/services/config.py`
- b) 内容:
  - `load_config` で `data.get("ai")` を読み、辞書なら各キーを型検査して `AIConfig` を構築
  - 不正値は警告（`_WARN_AI_INVALID` 等）を追加して既定値にフォールバック
  - `save_config` で `cfg.ai` が None でなければ `ai` セクションを書き出し（`local.api_key` が空文字なら省略しても良い）
- c) 依存タスク: TASK-A1

#### TASK-A3: `AIAgent` Protocol 拡張
- a) 変更ファイル: `src/aidd_fv/services/ai_agent.py`
- b) 内容: `AIErrorInfo` dataclass を追加。`AIAgent` Protocol に `provider` / `base_url` / `last_error` property を追加
- c) 依存タスク: なし

#### TASK-A4: `_HermesAdapter` の last_error 保持
- a) 変更ファイル: `src/aidd_fv/services/ai_agent.py`
- b) 内容:
  - `_HermesAdapter` に `_provider: str`, `_base_url: str | None`, `_last_error: AIErrorInfo | None = None` フィールドを追加
  - `chat()` で `AICallError` 発生時、raise 前に `self._last_error = AIErrorInfo(...)` を保存
  - 対応する property を実装
- c) 依存タスク: TASK-A3

#### TASK-A5: `create_ai_agent` の引数拡張と LM Studio 経路
- a) 変更ファイル: `src/aidd_fv/services/ai_agent.py`
- b) 内容:
  - `_create_hermes` を `(model, base_url=None, api_key=None, provider=None)` 受領に拡張し、`run_agent.AIAgent` へ素直に渡す
  - `create_ai_agent(ai_config, enabled, provider_override, base_url_override, model_override)` シグネチャに変更
  - provider=local 時: env API キー検出をスキップし、`api_key=ai_config.local.api_key or ""` を使用
  - provider=cloud 時: 従来どおり `detect_api_key_present()` で env チェック
- c) 依存タスク: TASK-A4

#### TASK-A6: HelpScreen の AI タブ追加
- a) 変更ファイル: `src/aidd_fv/commands/widgets/help_screen.py`
- b) 内容:
  - `__init__` に `agent: AIAgent | None = None`, `ai_config: AIConfig | None = None`, `config_path: Path | None = None` を追加（既存テスト互換のためデフォルト None）
  - `compose()` に `TabPane("AI", id="help-tab-ai")` を追加
  - `on_mount()` で AI タブ本体を mount（プロバイダ・モデル・base_url・API キー状態・最終エラー・config パス）
  - 最終エラーは赤字で表示
- c) 依存タスク: TASK-A3

#### TASK-A7: `tui` サブコマンドの統合
- a) 変更ファイル: `src/aidd_fv/commands/tui.py`
- b) 内容:
  - `--ai-provider local|cloud` と `--ai-base-url` オプションを追加
  - `load_config()` の戻り値から `ai_config` を取り出し、`create_ai_agent` に渡す
  - 結果の `agent` と `ai_config`, `get_config_path()` を `TuiApp` に渡す
- c) 依存タスク: TASK-A2, TASK-A5

#### TASK-A8: `TuiApp` の HelpScreen への引き渡し
- a) 変更ファイル: `src/aidd_fv/commands/tui_app.py`（および HelpScreen を push する箇所）
- b) 内容:
  - `TuiApp.__init__` に `ai_config: AIConfig | None = None`, `config_path: Path | None = None` を追加
  - `action_show_help` で HelpScreen に `agent`, `ai_config`, `config_path` を渡す
- c) 依存タスク: TASK-A6, TASK-A7

#### TASK-A9: `AIChatPanel` 軽微改修
- a) 変更ファイル: `src/aidd_fv/commands/widgets/ai_chat_panel.py`
- b) 内容:
  - `on_mount()` で `agent is not None and agent.last_error is not None` の場合、RichLog に短縮表示（`"[dim]last error: ...[/dim]"`）
  - 既存挙動は維持
- c) 依存タスク: TASK-A4

#### TASK-A10: テスト追加・更新
- a) 変更ファイル:
  - `tests/test_config.py`（または `test_config_ai.py` 新規）
  - `tests/test_ai_agent.py`
  - `tests/test_help_screen.py`
  - `tests/test_ai_chat_panel.py`
- b) 内容:
  - AIConfig の load/save 後方互換テスト（`ai` セクション欠落 → 既定値）
  - `_HermesAdapter` の `last_error` 保存テスト（chat が AICallError を投げたとき）
  - `create_ai_agent(provider="local")` 経路で env API キー無しでも生成成功するテスト
  - HelpScreen の AI タブ存在テスト（`#help-tab-ai` が query できる）
  - 既存テストが落ちないことの確認
- c) 依存タスク: TASK-A1〜A9

### フェーズ B（フェーズ 2）: 約 1 週間

- TUI 内 AI 設定編集 UI（HelpScreen の AI タブを Input ベースで編集可能化）
- 設定保存後の `create_ai_agent` リロード
- `last_error` 履歴（直近 5 件）の表示

### フェーズ C（フェーズ 3）: 未見積もり

- hermes-agent ツール実行（file 編集系）の段階的解禁
- コンテキストファイル機能の活用

---

## 7. テスト戦略

### 7.1 既存テスト維持
- `tests/test_ai_chat_panel.py`: 既存挙動を壊さない（`agent=None` 時 disabled、空文字 no-op、AICallError 表示）
- `tests/test_help_screen.py`: 既存タブ（Shortcuts）の検証は維持。`HelpScreen()` を引数なしで生成しても動作することを保証
- `tests/test_config_*.py`: `ai` セクション欠落の YAML が依然として読めることをテスト

### 7.2 新規テストカテゴリ
| カテゴリ | 対象 | 目的 |
|---------|------|------|
| Config I/O | AIConfig の load/save 後方互換 | 旧 config.yaml が壊れず読めることの保証 |
| AIAgent | `_HermesAdapter.last_error` | 例外時に `AIErrorInfo` が保存されることの検証 |
| AIAgent | `create_ai_agent(provider="local")` | env API キー無しで local プロバイダが起動できることの検証 |
| HelpScreen | AI タブの存在と表示内容 | `#help-tab-ai` の query、設定値表示、エラー赤字表示の smoke test |
| CLI | `tui --ai-provider local --ai-base-url ...` | オプション認識と config 上書きの検証（`CliRunner` で smoke test） |

### 7.3 手動検証項目
- LM Studio を実起動し、aidd-fv で会話できる
- LM Studio を停止した状態で chat → エラーが AI タブに表示される
- `ANTHROPIC_API_KEY` を unset し provider=cloud → AI タブで `(missing)` 表示
- `?` キーで AI タブが描画され、5 秒以内に表示される

---

## 8. リスクと対策

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|----------|------|
| LM Studio サーバ未起動時の起動失敗 | 中 | 中 | `create_ai_agent` で接続確認しない。初回 `chat()` で `AICallError` → `last_error` 経路 |
| frozen dataclass の構造変更による既存テスト破壊 | 高 | 低 | `AppConfig.ai` をデフォルト `None` で追加。既存コンストラクタ呼び出しに影響なし |
| API キーが誤って config.yaml に保存される | 中 | 中 | ドキュメントで env 推奨を明記。HelpScreen で API キー値を生表示しない |
| hermes-agent の `run_agent.AIAgent` API 変更 | 高 | 低 | バージョン pin（pyproject.toml の uv source）。`base_url` 等は kwargs で渡し、引数追加に強い |
| HelpScreen のテスト破壊 | 中 | 中 | `HelpScreen.__init__` の新規引数は全てオプショナル（デフォルト None）にする |
| ローカル LLM の応答品質が低くチャット価値が下がる | 中 | 中 | MVP 範囲外。デフォルトモデルを LM Studio で実用的なものに（フェーズ 2 で再評価） |

---

## 9. 依存関係と前提条件

### 9.1 ソフトウェア依存
- Python 3.12
- Typer / Textual（既存）
- hermes-agent（既存、pyproject.toml の uv source 経由）
- pyyaml（既存）
- **新規追加依存ゼロを目標**

### 9.2 前提条件
- ユーザーが LM Studio をインストール済み、または別の OpenAI 互換ローカルランタイムを動作させていること（local 利用時）
- クラウド利用時は `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` のいずれかが env に設定されていること
- `~/.config/aidd-fv/config.yaml` への書き込み権限があること

### 9.3 内部依存
- `services/ai_agent.py` の `_HermesAdapter` 拡張
- `services/config.py` の `AppConfig` / YAML I/O 拡張
- `commands/widgets/help_screen.py` の `TabbedContent` 拡張ポイント
- `commands/widgets/ai_chat_panel.py` の最小改修
- `commands/tui.py` / `commands/tui_app.py` の引数引き回し

---

## 10. 成功の指標（KPI）

### 10.1 機能指標（MVP リリース時）
- LM Studio 接続でチャット往復が成功する（local 既定で env API キー無し起動）
- `?` キーから AI タブが開け、現在のプロバイダ・モデル・base_url が正しく表示される
- LM Studio 停止状態での chat 失敗時、AI タブに `last_error` が赤字でタイムスタンプ付き表示される
- 既存の Anthropic 経路が破壊されない（cloud provider でリグレッションなし）

### 10.2 品質指標
- `uv run pytest` が全件 PASS
- `uv run ruff check .` が警告ゼロ
- `uv run ruff format --check .` が PASS
- 新規・既存テストカバレッジが既存値以上を維持

### 10.3 利用指標（リリース後 1 ヶ月）
- 開発者本人が LM Studio で日常的にチャット使用継続している
- 通信エラー発生時の自己解決率（手動ログ）

---

## 11. リリース計画

### マイルストーン
1. **M1: 基盤整備**（TASK-A1〜A5、約 2 日）
   - AIConfig dataclass、YAML I/O、AIAgent Protocol、_HermesAdapter 拡張、create_ai_agent シグネチャ変更
2. **M2: UI 統合**（TASK-A6〜A9、約 2 日）
   - HelpScreen AI タブ、tui サブコマンド統合、AIChatPanel 軽微改修
3. **M3: テスト整備**（TASK-A10、約 1 日）
   - 新規テスト追加、既存テスト互換性確認
4. **M4: ドラフトレビュー → 本リリース**
   - 手動検証（LM Studio 実起動）、ruff/pytest 通過、main へマージ

### 段階的ロールアウト
- ローカル開発環境のみ（パッケージ配布は当面なし）
- main 直接マージ。フィーチャーフラグなし（CLI `--no-ai` で完全無効化可能）

### ドキュメント更新
- `docs/dev/context.md` に AI セクションを追加
- 必要なら CLAUDE.md の Project Rules に AI 関連の運用方針（API キー env 推奨等）を追記

---

## 12. 関連ドキュメント

- [セッションインデックス](./index.md)
- [会話履歴](./conversation.md)
- [整理されたコンテキスト](./context.md)
- [調査結果](./research.md)
- 既存実装:
  - `src/aidd_fv/services/ai_agent.py`
  - `src/aidd_fv/services/config.py`
  - `src/aidd_fv/commands/widgets/help_screen.py`
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py`
  - `src/aidd_fv/commands/tui.py`
  - `pyproject.toml`
- 既存テスト:
  - `tests/test_ai_chat_panel.py`
  - `tests/test_help_screen.py`
  - `tests/test_config_*.py`
- 外部:
  - hermes-agent `run_agent.AIAgent` シグネチャ（venv 内 `run_agent.py`）
  - LM Studio Local Server: `http://localhost:1234/v1`

---

[← インデックスに戻る](./index.md)
