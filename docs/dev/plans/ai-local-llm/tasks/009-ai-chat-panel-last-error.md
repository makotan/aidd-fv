---
id: "009"
title: "AIChatPanel で last_error を起動時に短縮表示"
status: done
priority: 3
dependencies: ["004"]
estimated_complexity: low
---

# Task: AIChatPanel で last_error を起動時に短縮表示

## Goal

`AIChatPanel.on_mount()` で `agent is not None and agent.last_error is not None` のとき、RichLog に直近エラーを短縮表示（`"[dim]last error: <message>[/dim]"`）する。既存挙動（agent=None 時 disabled、`AICallError` 表示）は維持する。

## Interfaces

```python
class AIChatPanel(Widget):
    def on_mount(self) -> None:
        if self._agent is None:
            log = self.query_one("#ai-log", RichLog)
            log.write("[dim]AI disabled. Set an API key and restart.[/dim]")
            return
        # 🔵 新規: 直近エラーがあれば短縮表示
        last_err = self._agent.last_error
        if last_err is not None:
            log = self.query_one("#ai-log", RichLog)
            log.write(
                f"[dim]last error: {last_err.message} ({last_err.timestamp})[/dim]"
            )
```

## Test Strategy

- [ ] `agent=None` 時、既存どおり `"AI disabled..."` が RichLog に出る（既存テスト維持）
- [ ] `agent.last_error is None` 時、追加メッセージは出ない
- [ ] `agent.last_error` がある時、`"last error: <message> (<timestamp>)"` が `[dim]` markup で 1 行表示される
- [ ] `agent` がモック（`last_error` property 必須）でも例外を起こさない

## Implementation Notes

- 参照すべき既存コード: `src/aidd_fv/commands/widgets/ai_chat_panel.py:49-52`（既存 `on_mount`）
- 既存ロジックの末尾に追加するだけ。`agent=None` の早期 return を加えると分岐が読みやすい
- 表示は **markup** (`[dim]...[/dim]`) で。色付け CSS クラスは不要
- 行長 88 文字

## Files

- 変更: `src/aidd_fv/commands/widgets/ai_chat_panel.py`
- テスト: `tests/test_ai_chat_panel.py`
