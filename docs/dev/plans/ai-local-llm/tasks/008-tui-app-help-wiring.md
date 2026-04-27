---
id: "008"
title: "TuiApp に ai_config / config_path を引き渡し HelpScreen に伝搬"
status: done
priority: 2
dependencies: ["006", "007"]
estimated_complexity: low
---

# Task: TuiApp に ai_config / config_path を引き渡し HelpScreen に伝搬

## Goal

`TuiApp.__init__` に `ai_config: AIConfig | None = None`, `config_path: Path | None = None` をキーワード引数として追加し、`action_show_help` で HelpScreen に `agent`, `ai_config`, `config_path` を渡す。

## Interfaces

```python
class TuiApp(App):
    def __init__(
        self,
        *,
        root_path: Path,
        agent: AIAgent | None = None,
        show_hidden: bool = False,
        ai_config: AIConfig | None = None,         # 🔵 新規
        config_path: Path | None = None,           # 🔵 新規
    ) -> None:
        super().__init__()
        ...
        self._ai_config = ai_config
        self._config_path = config_path

    def action_show_help(self) -> None:
        current = _resolve_current_pane(self)      # 既存
        self.push_screen(
            HelpScreen(
                current,
                agent=self._agent,
                ai_config=self._ai_config,
                config_path=self._config_path,
            )
        )
```

## Test Strategy

- [ ] `TuiApp(root_path=...)` が引数なしオプションで生成できる（既存テスト互換）
- [ ] `TuiApp(root_path=..., ai_config=AIConfig(), config_path=Path("/tmp/x"))` が生成できる
- [ ] `action_show_help` 経由で push された HelpScreen が `agent` / `ai_config` / `config_path` を保持している（pilot テストで `app.screen.query_one("#help-tab-ai")` 等で確認）
- [ ] 既存 `tests/test_tui_app_*.py` 群が引き続き PASS（特に `test_tui_app_pane_size.py`, `test_tui_app_toggle.py`, `test_tui_app_pane_persistence.py`）

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/tui_app.py`（`TuiApp` 本体、`action_show_help` 周り）
- 引数追加はキーワード専用（`*,` 後ろ）。デフォルト None で既存呼び出しを破壊しない
- `action_show_help` の現在の HelpScreen 生成箇所だけを修正する。HelpScreen 自体の構造拡張は 006 で完了済み
- 行長 88 文字、絶対インポート

## Files

- 変更: `src/aidd_fv/commands/tui_app.py`
- テスト: `tests/test_tui_app_help.py`（新規 or 既存ファイルに追加）
