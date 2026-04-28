---
id: "005"
title: "AIChatPanel に #ai-header (Static) を追加"
status: done
priority: 2
dependencies: []
estimated_complexity: low
---

# Task: AIChatPanel に #ai-header (Static) を追加

## Goal

`AIChatPanel.compose()` の先頭に `Static("AI", id="ai-header", classes="pane-title")` を yield し、折りたたみ時もタイトルが見えるようにする。`#ai-input` の `dock: bottom` を維持しつつ最上段にタイトル行を追加する。

## Interfaces

```python
class AIChatPanel(Widget):
    def compose(self) -> ComposeResult:
        yield Static("AI", id="ai-header", classes="pane-title")  # 🔵 NEW
        yield RichLog(id="ai-log", wrap=True, markup=True)
        if self._agent is None:
            yield Input(
                placeholder="AI disabled - set ANTHROPIC_API_KEY etc.",
                disabled=True, id="ai-input",
            )
        else:
            yield Input(placeholder="Ask the AI...", id="ai-input")
```

> 信号機: 🔵 (PRD §5.4 で確定。既存 GitInfoPanel `#git-header` パターンと対称)

## Test Strategy

- [ ] AIChatPanel をマウントすると `#ai-header` が query 可能
- [ ] `#ai-header` のテキストが "AI"
- [ ] `#ai-header` が `pane-title` クラスを持つ
- [ ] `#ai-log` / `#ai-input` の既存挙動 (RichLog 書き込み, Input 送信) に回帰がない
- [ ] エージェント未設定時 (`agent=None`) でも `#ai-header` は表示される

## Implementation Notes

- 参照すべき既存コード:
  - `src/aidd_fv/commands/widgets/ai_chat_panel.py:37-46` (現 compose)
  - `src/aidd_fv/commands/widgets/git_info_panel.py` (`#git-header` 実装パターン)
- 実装のヒント:
  - `Static` の import を追加 (`from textual.widgets import Static, ...`)
  - 既存の `on_mount` / `_append_*` ロジックは無変更
- 注意事項: 既存テスト `test_ai_chat_panel*.py` が `query_one("#ai-log")` 等で先頭子ウィジェット位置を仮定していないか確認

## Files

- 変更: `src/aidd_fv/commands/widgets/ai_chat_panel.py`
- テスト: 既存 `tests/test_ai_chat_panel*.py` の拡張、または `tests/test_ai_chat_panel_header.py` 新規
