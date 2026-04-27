---
id: "006"
title: "HelpScreen に AI タブを追加"
status: done
priority: 2
dependencies: ["003"]
estimated_complexity: medium
---

# Task: HelpScreen に AI タブを追加

## Goal

`HelpScreen` の `TabbedContent` に `TabPane("AI", id="help-tab-ai")` を追加し、現在のプロバイダ・モデル・base_url・API キー状態・直近通信エラー・config.yaml パスを表示する。既存 `Shortcuts` タブの動作は保持し、`HelpScreen()` の引数なし生成も維持する。

## Interfaces

```python
class HelpScreen(ModalScreen[None]):
    def __init__(
        self,
        current_pane: Widget | None = None,
        *,
        agent: AIAgent | None = None,                # 🔵 既存テスト互換のためデフォルト None
        ai_config: AIConfig | None = None,           # 🔵
        config_path: Path | None = None,             # 🔵
    ) -> None: ...

    def compose(self) -> ComposeResult:
        with TabbedContent(id="help-tabs"):
            with TabPane("Shortcuts", id="help-tab-shortcuts"):  # 🔵 既存
                yield VerticalScroll(id="help-shortcuts-body")
            with TabPane("AI", id="help-tab-ai"):                # 🔵 新規
                yield VerticalScroll(id="help-ai-body")

    def on_mount(self) -> None:
        # 既存 Shortcuts セクション描画
        self._render_shortcuts()
        # 🔵 新規 AI セクション描画
        self._render_ai_tab()
```

表示内容（PRD §5.4 のレイアウト）:

```
Provider:    local
Model:       lmstudio-community/Llama-3.2-3B-Instruct
Base URL:    http://localhost:1234/v1
API Key:     (not required for local)

Cloud (待機):
  Model:     anthropic/claude-sonnet-4
  API Key:   ANTHROPIC_API_KEY (set)

── 直近の通信エラー ──
2026-04-27T13:42:15
Connection refused: http://localhost:1234/v1     # [red] スタイル

Config: /Users/.../aidd-fv/config.yaml
```

API キー状態判定（`_format_cloud_api_key_status() -> str`）:
- `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `OPENROUTER_API_KEY` のいずれかが env にあれば `<env名> (set)`
- なければ `(missing)`
- API キー値そのものは表示しない

## Test Strategy

- [ ] `HelpScreen()`（引数なし）でも生成・mount でき既存テストが PASS（`agent=None, ai_config=None, config_path=None`）
- [ ] AI タブ pane が `query_one("#help-tab-ai")` で取得できる
- [ ] `agent is None` の場合、AI タブに「AI 無効」相当の表示と ai_config の設定値が出る
- [ ] `agent.last_error is None` の場合、エラー欄に `(なし)` と表示される
- [ ] `agent.last_error` がある場合、`message` と `timestamp` が赤字で表示される（クラスまたは markup `[red]` を確認）
- [ ] `provider == "local"` の API Key 行は `(not required for local)` 表示
- [ ] `provider == "cloud"` の API Key 行は env 値の `(set)` / `(missing)` 表示で生キーは出ない
- [ ] `config_path` が渡されていれば `Config: <path>` が末尾に出る、None なら省略
- [ ] 既存 `tests/test_help_screen.py` の Shortcuts タブ系テストが引き続き PASS

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/help_screen.py:93-189`（既存 `HelpScreen`）
- `compose()` 内で `with TabbedContent(...)` の内側に並列で `TabPane` を追加する（Textual の API）
- `on_mount` を `_render_shortcuts()` と `_render_ai_tab()` に分割すると保守性向上
- AI タブは `Static` / `Label` ベースで十分（同期描画、PRD NFR 50ms 以内）
- API キー状態判定は `services.ai_agent.API_KEY_ENV_VARS` を再利用
- 赤字スタイルは既存 `[red]` markup または CSS クラスで（既存 `tui_app.tcss` の慣習に合わせる）
- 行長 88 文字
- `Path` インポート追加
- 新規引数は **キーワード専用**（`*,` の後に置く）にして既存 positional `current_pane` を破壊しない

## Files

- 変更: `src/aidd_fv/commands/widgets/help_screen.py`
- 変更（任意）: `src/aidd_fv/commands/tui_app.tcss`（赤字クラス追加する場合）
- テスト: `tests/test_help_screen.py`
