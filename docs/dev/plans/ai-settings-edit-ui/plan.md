# Plan: ai-settings-edit-ui

> Source PRD: [`.dcs/20260427150506_ai_settings_edit_ui/prd.md`](../../../../.dcs/20260427150506_ai_settings_edit_ui/prd.md)
> 上流 Plan: [`docs/dev/plans/ai-local-llm/plan.md`](../ai-local-llm/plan.md)
> 関連 PRD (上流): `.dcs/20260427133544_ai_feature_local_llm/prd.md`

## Requirements Summary

aidd-fv (Textual TUI) のグローバル `?` で開く `HelpScreen` (ModalScreen) の **AI タブを読み取り専用からインプレース編集 UI へ拡張**する。フォームで AI 設定を編集 → **接続テスト**（local: `/v1/models` GET / cloud: `agent.chat("ping")`）で検証 → 成功時のみ `config.yaml` に **保存** → 内部 `AIAgent` を `create_ai_agent()` で再生成し稼働中の `AIChatPanel` に **動的差し替え**する。**TUI 再起動不要**で AI 接続先を切替できることが本 Plan の達成目標。

### MVP スコープ (PRD §3.1)

| ID | 機能 | 優先度 |
| --- | --- | --- |
| F1 | AI タブのインプレース編集 UI (Provider RadioSet / Local Input 群 / Cloud Model Label) | Must |
| F2 | Test ボタン: `@work(thread=True)` + 30s timeout で local/cloud 接続テスト | Must |
| F3 | Save ボタン: Test 成功時のみ有効。`replace(app_cfg, ai=new_ai)` → `save_config()` | Must |
| F4 | agent / AIChatPanel の動的差し替え (`replace_ai_agent` / `set_agent`) | Must |
| F5 | CLI override の独立保持 (フォーム初期値は `AppConfig.ai`、CLI override 非反映) | Should |
| F6 | Reset ボタン: フォームを初期値スナップショットへ戻す | Should |
| F7 | 未保存編集の閉鎖はそのまま破棄 (確認ダイアログなし) | Must |
| F8 | バリデーション: `base_url` / `model` の空文字・スキーム検査 | Must |

### MVP 非対象 (PRD §3.2)

- Cloud Model の編集 UI (表示のみ)
- API キーの暗号化保存 (オプトイン平文保存のみ)
- Schema migration / 複数プロファイル
- 並列呼出 / 自動フォールバック / 会話履歴永続化

## Design Overview

### アーキテクチャ変更箇所 (PRD §5.1)

```
src/aidd_fv/commands/tui.py
  └ TuiApp(ai_config=cfg.ai, config_path=get_config_path())   # 既存

src/aidd_fv/commands/tui_app.py
  ├ self._ai_config / self._config_path / self._loaded_cfg   # 既存
  ├ action_show_help() に app_config=self._loaded_cfg を追加伝搬   ★F4/F5
  └ replace_ai_agent() -> None                                ★F4 新設

src/aidd_fv/commands/widgets/help_screen.py
  ├ __init__(..., app_config: AppConfig | None = None)        ★F4 後方互換
  ├ _render_ai_tab() を Input/RadioSet/Checkbox/Button へ刷新  ★F1
  ├ on_button_pressed(Test|Save|Reset)                       ★F2/F3/F6
  ├ @work(thread=True) で urllib or agent.chat("ping")        ★F2
  └ Save 成功時に self.app.replace_ai_agent() を呼ぶ          ★F4

src/aidd_fv/commands/widgets/ai_chat_panel.py
  └ set_agent(agent: AIAgent | None) -> None                  ★F4 新設

src/aidd_fv/services/ai_agent.py / config.py                  # 差分なし (既存仕様流用)
```

### インターフェースファースト契約

```python
# AIChatPanel (新設メソッド)
def set_agent(self, agent: AIAgent | None) -> None:
    """🔵 self._agent 差し替え + Input.disabled/placeholder 再設定 +
    RichLog に [dim]AI agent reloaded[/dim] 追記。メインスレッド限定。"""

# TuiApp (新設メソッド)
def replace_ai_agent(self) -> None:
    """🔵 self._ai_config (CLI override 反映前) から create_ai_agent() で再生成し、
    self._agent を更新、AIChatPanel.set_agent() を呼ぶ。"""

# HelpScreen (シグネチャ拡張)
def __init__(
    self,
    current_pane: Widget | None = None,
    *,
    agent: AIAgent | None = None,
    ai_config: AIConfig | None = None,
    config_path: Path | None = None,
    app_config: AppConfig | None = None,   # ★新設 (後方互換 None 許容)
) -> None: ...
```

### フォーム要素 (AI タブ最終構造 / PRD §5.4)

| 順 | Widget | id | 備考 |
| --- | --- | --- | --- |
| 1 | Hint Static | - | `Note: CLI override は UI 編集値より優先されません` |
| 2 | RadioSet (`local`/`cloud`) | `ai-form-provider` | |
| 3 | Local Base URL Input | `ai-form-local-base-url` | |
| 4 | Local Model Input | `ai-form-local-model` | |
| 5 | Local API Key Input (`password=True`) | `ai-form-local-api-key` | |
| 6 | "Local API Key を保存する" Checkbox | `ai-form-save-api-key` | デフォルト OFF |
| 7 | Cloud Model Label (表示のみ) | - | 編集対象外 |
| 8 | `[Test] [Save] [Reset]` Button 群 (Horizontal) | `ai-form-test/save/reset` | Save 初期 disabled |
| 9 | Status Static | `ai-form-status` | テスト/保存ステータス |
| 10 | 既存「直近通信エラー」+ Config パス | - | 末尾に維持 |

### トランジェント状態 (HelpScreen インスタンス内)

| 属性 | 型 | 用途 |
| --- | --- | --- |
| `_initial_ai_config` | `AIConfig` | Reset 用スナップショット (タブ初期化時固定) |
| `_test_ok_for_values` | `tuple \| None` | Test 成功時のフォーム値タプル。Save 直前に同一かを照合 |
| `_app_config` | `AppConfig \| None` | Save 時に `replace(app_cfg, ai=new_ai)` のベースに使う |

### 接続テスト実装 (PRD §5.5)

- **local**: `url = base_url.rstrip("/") + "/models"`、`urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key or 'lm-studio'}"})`、`urlopen(req, timeout=30)` 同期。HTTP 200 で OK、`HTTPError` / `URLError` / `socket.timeout` / `ValueError` を補足し短いメッセージへ整形。
- **cloud**: `temp_ai = AIConfig(provider="cloud", local=…, cloud=AICloudConfig(model=ai_config.cloud.model))` → `agent = create_ai_agent(temp_ai, enabled=True)` → `agent is None` なら `Test failed: API key not set or hermes unavailable`、`agent.chat("ping")` を `Future.result(timeout=30)` で実行。

### 信号機サマリ

- 🔵 設計の大半 (PRD で明示済みのフォーム構造、I/F、Test/Save 振る舞い、命名)
- 🟡 cloud Test の `Future.result(timeout=30)` ガード方式 (PRD §5.5 / リスク表でベストプラクティスとして指示)
- 🔴 なし (要再確認の項目は PRD で全て確定済み)

## Task Dependency Graph

```
001 (set_agent)             ─┐
                             ├─→ 003 (replace_ai_agent)
002 (HelpScreen app_config) ─┘                       │
                                                     │
004 (form-builder/validation pure) ─→ 005 (form UI) ─┼─→ 006 (test worker) ─┐
                                                     │                      │
                                                     └─→ 007 (save/reset) ──┴─→ 008 (integration & quality gate)
```

| ID | タイトル | 依存 | 複雑度 |
| --- | --- | --- | --- |
| 001 | AIChatPanel.set_agent を追加 | - | low |
| 002 | HelpScreen に app_config 引数を追加 | - | low |
| 003 | TuiApp.replace_ai_agent と action_show_help 拡張 | 001, 002 | medium |
| 004 | フォーム値→AIConfig 純関数とバリデーション | - | low |
| 005 | HelpScreen の AI タブをフォーム化 | 002, 004 | medium |
| 006 | 接続テスト worker (local/cloud + 30s timeout) | 004, 005 | high |
| 007 | Save/Reset ハンドラ (replace_ai_agent 連携) | 003, 005, 006 | medium |
| 008 | Pilot 統合テスト + ruff/format クオリティゲート | 全タスク | medium |

## Cross-Plan Dependencies

- **`docs/dev/plans/ai-local-llm/plan.md`** (上流): 本 Plan は ai-local-llm MVP の **「TUI 内 AI 設定編集 UI」非対象項目** を解消する位置付け。`AIConfig` / `AILocalConfig` / `AICloudConfig` / `create_ai_agent()` / `_HermesAdapter.last_error` / `save_config(api_key 空省略)` などはすべて ai-local-llm Plan で実装済みの仕様をそのまま再利用する。
- 本 Plan で **既存 I/F の破壊的変更は行わない**。`HelpScreen` / `TuiApp.__init__` / `AIChatPanel.__init__` の追加引数はすべてキーワード専用 + デフォルト None で後方互換を維持する。

## Reports

タスク完了レポートは `docs/dev/plans/ai-settings-edit-ui/reports/` に各タスクごとに保存する。
