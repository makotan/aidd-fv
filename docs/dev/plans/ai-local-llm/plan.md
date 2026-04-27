# Plan: ai-local-llm

> Source PRD: [.dcs/20260427133544_ai_feature_local_llm/prd.md](../../../../.dcs/20260427133544_ai_feature_local_llm/prd.md)
> Mode: Lightweight（PRDがすでに詳細仕様を含むため、設計とタスク分解にフォーカス）
> Created: 2026-04-27

## Requirements Summary

aidd-fv の右下ペイン (`AIChatPanel`) で稼働中のクラウド LLM チャットを拡張し、**ローカル LLM (LM Studio, OpenAI 互換 API) を最優先プロバイダ**として選択可能にする。設定は `config.yaml` の `ai` セクションへ永続化。`HelpScreen` に「AI」タブを追加して現在のプロバイダ・モデル・base_url・API キー状態・直近通信エラーを可視化する。

主要要件:
- **FR-01..FR-09**（PRD §3.1）: AIConfig dataclass、AppConfig.ai 拡張、YAML I/O 拡張、AIAgent.last_error、create_ai_agent 引数拡張、起動時エラー保持、HelpScreen AI タブ、CLI `--ai-provider/--ai-base-url`、AIChatPanel 軽微改修
- **NFR**: UI ブロックなし、HelpScreen 描画 50ms 以内、API キー env 推奨で `(set)/(missing)` のみ表示
- **後方互換性**: `ai` セクション欠落時は既定値で起動。`HelpScreen()` 引数なし生成も維持。`AppConfig.ai: AIConfig | None = None` で既存コンストラクタ呼び出しを破壊しない
- **新規依存ゼロ**

非対象（MVP外）:
- TUI 内 AI 設定編集 UI
- API キーの YAML 保存推奨
- 並列呼出 / 自動フォールバック
- 会話履歴の永続化
- hermes-agent ツール実行解禁

## Design Overview

### アーキテクチャ

```
commands/tui.py
  ├ --ai-provider / --ai-base-url 受領
  ├ load_config() → AppConfig.ai
  └ create_ai_agent(ai_config, *, override...) → AIAgent | None
            │
            ▼
services/ai_agent.py
  ├ AIErrorInfo (dataclass)
  ├ AIAgent Protocol: + provider / base_url / last_error
  ├ _HermesAdapter: _provider / _base_url / _last_error 保持、chat 失敗時に保存
  └ create_ai_agent: provider=local 経路で env キー検出スキップ、空 api_key 許容
            │
            ▼
services/config.py
  └ AILocalConfig / AICloudConfig / AIConfig (frozen dataclass)
            │
            ▼
commands/widgets/help_screen.py
  └ TabbedContent: + TabPane("AI", id="help-tab-ai")
       Provider / Model / Base URL / API Key state / last_error / Config path
```

### インターフェース契約（dev-impl の参照点）

#### `services/config.py`

```python
@dataclass(frozen=True)
class AILocalConfig:
    base_url: str = "http://localhost:1234/v1"   # 🔵 PRD §5.2
    model: str = "lmstudio-community/Llama-3.2-3B-Instruct"   # 🟡 PRD 既定値（実用性は再評価予定）
    api_key: str = ""                            # 🔵 LM Studio はデフォルト不要

@dataclass(frozen=True)
class AICloudConfig:
    model: str = "anthropic/claude-sonnet-4"     # 🔵 既存 DEFAULT_MODEL 踏襲

@dataclass(frozen=True)
class AIConfig:
    provider: str = "local"                      # 🔵 "local" | "cloud"
    local: AILocalConfig = AILocalConfig()       # 🔵 frozen dataclass のデフォルトファクトリ
    cloud: AICloudConfig = AICloudConfig()

@dataclass(frozen=True)
class AppConfig:
    version: int
    tree_width: int | None
    right_width: int | None
    right_visible: bool = True
    theme: str | None = None
    ai: AIConfig | None = None                   # 🔵 末尾フィールド／後方互換
```

YAML ラウンドトリップ:
- `load_config`: `data.get("ai")` を読み、辞書なら型検査で AIConfig を構築。不正値は警告 (`_WARN_AI_INVALID`) → 既定値フォールバック。`ai` セクション欠落時は `AppConfig.ai = None`（→ 利用側で `AIConfig()` の既定相当として扱う）
- `save_config`: `cfg.ai is not None` なら `ai` セクション書き出し（local.api_key が空文字なら省略可）

#### `services/ai_agent.py`

```python
@dataclass
class AIErrorInfo:                                # 🔵 PRD §5.3
    message: str
    timestamp: str                                # ISO 8601

class AIAgent(Protocol):                          # 既存 + property 3 種
    @property
    def provider(self) -> str: ...                # 🔵 "local" | "cloud"
    @property
    def base_url(self) -> str | None: ...         # 🔵 local 時のみ非 None 想定
    @property
    def last_error(self) -> AIErrorInfo | None: ... # 🔵 直近 chat 失敗

def create_ai_agent(
    ai_config: AIConfig | None = None,
    *,
    enabled: bool = True,
    provider_override: str | None = None,         # 🔵 CLI --ai-provider
    base_url_override: str | None = None,         # 🔵 CLI --ai-base-url
    model_override: str | None = None,            # 🔵 CLI --model（互換）
) -> AIAgent | None: ...
```

挙動:
- `enabled=False` → `None`
- `provider="local"`: env API キー検出スキップ。`api_key=local.api_key or ""`、`base_url=local.base_url`、`model=local.model` を hermes に渡す
- `provider="cloud"`: 従来通り `detect_api_key_present()` で env チェック（不足なら `None`）。`base_url=None`、`model=cloud.model`
- hermes-agent ImportError → `None`（MVP 簡易: PRD §5.3 末尾「実装容易性優先」で None 返却を維持）
- `chat()` で `AICallError` 発生時、raise 前に `self._last_error = AIErrorInfo(message=str(exc), timestamp=...)` を保存

> 🟡 推測: hermes-agent の `run_agent.AIAgent` が `base_url` / `api_key` を kwargs で受け取る前提。受け取らない場合は実装時に kwargs 名を確認する（PRD §9.1 リスク欄に該当）。

#### `commands/widgets/help_screen.py`

```python
class HelpScreen(ModalScreen[None]):
    def __init__(
        self,
        current_pane: Widget | None = None,
        *,
        agent: AIAgent | None = None,             # 🔵 既存テスト互換のためデフォルト None
        ai_config: AIConfig | None = None,
        config_path: Path | None = None,
    ) -> None: ...
```

`compose()` で `TabPane("AI", id="help-tab-ai")` を追加。`on_mount()` の AI タブ描画は同期で完結（設定値読み出しのみ、PRD NFR 50ms以内）。`agent` が `None` のときは「AI 無効」＋ ai_config の設定値を表示。`agent.last_error` が None のときは「(なし)」。API キー値は表示せず `(set)/(missing)/(not required for local)` のみ。

#### `commands/tui.py`

`--ai-provider local|cloud`（デフォルト None=config 採用）と `--ai-base-url`（同）を追加。`load_config` から `ai_config` を取り出し、`create_ai_agent(ai_config, ..., provider_override=..., base_url_override=..., model_override=model)` を呼ぶ。

#### `commands/tui_app.py`

`TuiApp.__init__` に `ai_config: AIConfig | None = None`, `config_path: Path | None = None` を追加。`action_show_help` で `HelpScreen(current, agent=..., ai_config=..., config_path=...)` を push。

## Task Dependency Graph

```
001 AIConfig dataclass (low)               ───┐
                                              ▼
002 YAML I/O ai セクション (medium) ──────────┐
                                              │
003 AIErrorInfo + AIAgent Protocol 拡張 (low) ┤
                                              ▼
004 _HermesAdapter last_error 保持 (medium)──┐
                                              │
005 create_ai_agent 引数拡張 + local 経路 ────┤(deps 001, 004)
                                              │
006 HelpScreen AI タブ (medium) ──────────────┤(deps 003)
                                              │
007 tui CLI オプション追加 (medium) ──────────┤(deps 002, 005)
                                              │
008 TuiApp / HelpScreen 引き渡し (low) ───────┤(deps 006, 007)
                                              │
009 AIChatPanel last_error 短縮表示 (low) ────┤(deps 004)
                                              │
010 統合テスト & 既存テスト互換確認 (medium)──┘(deps 001-009)
```

実装順は 001 → 002 → 003 → 004 → 005 → 006 → 007 → 008 → 009 → 010。
M1（基盤: 001-005）→ M2（UI 統合: 006-009）→ M3（テスト整備: 010）。

## Cross-Plan Dependencies

- `pane-size-config` / `theme-persistence` / `right-pane-toggle`: `AppConfig` を拡張するため、これらのテストが落ちないことを 002/010 で確認する。
- `shortcut-help-overlay`: `HelpScreen` の TabbedContent 構造を継承する。既存 `help-tab-shortcuts` を破壊しない（006）。
- `split-tui-app`: `TuiApp.__init__` の引数追加（008）はこの Plan の責務範囲。

## Confidence Summary（信号機）

- 🔵 多数: 既存 `AppConfig` / `_HermesAdapter` / `HelpScreen` パターンの自然な拡張
- 🟡 数件: hermes-agent `run_agent.AIAgent` の kwargs 受領（base_url / api_key）は実装時にバージョン確認が必要
- 🔴 なし（PRD で全アーキテクチャ判断済み）

## Reference Files

- 既存実装: `src/aidd_fv/services/config.py`, `src/aidd_fv/services/ai_agent.py`, `src/aidd_fv/commands/tui.py`, `src/aidd_fv/commands/widgets/help_screen.py`, `src/aidd_fv/commands/widgets/ai_chat_panel.py`
- 既存テスト: `tests/test_config_service.py`, `tests/test_ai_chat_panel.py`, `tests/test_help_screen.py`
- PRD: `.dcs/20260427133544_ai_feature_local_llm/prd.md`
- Context: `.dcs/20260427133544_ai_feature_local_llm/context.md`, `docs/dev/context.md`
