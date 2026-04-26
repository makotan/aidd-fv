---
id: "010"
title: "AIChatPanel（@work で AI 呼出 / RichLog 履歴）"
status: done
priority: 2
dependencies: ["004", "006"]
estimated_complexity: high
---

# Task: AIChatPanel（@work で AI 呼出 / RichLog 履歴）

## Goal

右下のペインに `RichLog` + `Input` を持つ `AIChatPanel` を実装し、`@work(thread=True)` で `AIAgent.chat()` を呼び出して結果を RichLog に追記する。`agent is None`（AI 無効）のときは Input を disabled にし、注意メッセージを表示する。1 セッション中はエージェント内部のターン履歴が保持される。

## Interfaces

```python
# src/agent_tsumiki/commands/widgets/ai_chat_panel.py
from __future__ import annotations

from textual import work
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input, RichLog

from agent_tsumiki.services.ai_agent import (
    AIAgent,
    AICallError,
    ChatTurn,
    FileContext,
)


class AIChatPanel(Widget):                                   # 🔵
    """Right-bottom panel: RichLog history + Input."""

    def __init__(
        self,
        *,
        agent: AIAgent | None,
        id: str | None = None,
    ) -> None:
        super().__init__(id=id)
        self._agent = agent

    def compose(self) -> ComposeResult:                      # 🔵 FR-006
        yield RichLog(id="ai-log", wrap=True, markup=True)
        if self._agent is None:                              # 🔵 FR-202 / NFR-201
            yield Input(
                placeholder="AI disabled — set ANTHROPIC_API_KEY etc.",
                disabled=True,
                id="ai-input",
            )
        else:
            yield Input(placeholder="Ask the AI...", id="ai-input")

    def on_mount(self) -> None:
        if self._agent is None:
            log = self.query_one("#ai-log", RichLog)
            log.write("[dim]AI disabled. Set an API key and restart.[/dim]")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text or self._agent is None:
            return
        event.input.value = ""
        self._submit(text)

    def _submit(self, text: str) -> None:
        self._append_user(text)
        self._call_agent_worker(text)

    def _append_user(self, text: str) -> None:
        log = self.query_one("#ai-log", RichLog)
        log.write(f"[bold cyan]> {text}[/bold cyan]")

    def _append_ai(self, text: str) -> None:
        log = self.query_one("#ai-log", RichLog)
        log.write(text)

    def _append_error(self, text: str) -> None:
        log = self.query_one("#ai-log", RichLog)
        log.write(f"[red]error: {text}[/red]")

    @work(thread=True, exclusive=False)                      # 🔵 FR-205 / NFR-002
    def _call_agent_worker(self, text: str) -> None:
        agent = self._agent
        assert agent is not None
        try:
            response = agent.chat(text)
        except AICallError as e:
            self.app.call_from_thread(self._append_error, str(e))
            return
        self.app.call_from_thread(self._append_ai, response)

    # コマンドパレット連携用 API
    def submit_with_context(
        self,
        prompt: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> None:                                               # 🔵 TASK-011 で利用
        if self._agent is None:
            return
        self._append_user(prompt)
        self._call_agent_worker_with_context(prompt, file_context, diff_context)

    @work(thread=True, exclusive=False)
    def _call_agent_worker_with_context(self, prompt, file_ctx, diff_ctx) -> None:
        agent = self._agent
        assert agent is not None
        try:
            response = agent.chat(
                prompt, file_context=file_ctx, diff_context=diff_ctx,
            )
        except AICallError as e:
            self.app.call_from_thread(self._append_error, str(e))
            return
        self.app.call_from_thread(self._append_ai, response)
```

```python
# tui_app.py 差分
from agent_tsumiki.commands.widgets.ai_chat_panel import AIChatPanel


class TuiApp(App[None]):
    def compose(self) -> ComposeResult:
        ...
        with Vertical(id="right"):
            yield GitInfoPanel(...)
            yield AIChatPanel(agent=self._agent, id="ai")
        yield Footer()
```

## Test Strategy

- [ ] fake `AIAgent`（`chat()` が固定文字列を返す）を注入して Pilot 起動 → `pilot.press(...)` で Input に文字列 + Enter → RichLog に user 行と AI 応答行が追加
- [ ] 空文字 Enter で何も追記されない、`agent.chat` が呼ばれない（spy）
- [ ] `agent=None` で起動時に RichLog に「AI disabled.」メッセージ、Input は `disabled` 属性
- [ ] `agent=None` 状態で何かタイプ + Enter しても `agent.chat` は呼ばれない（呼べない）
- [ ] 連続送信で fake agent.history が `[user, assistant, user, assistant]` の順で成長
- [ ] fake agent が `time.sleep(0.5)` で擬似遅延しても、その間に `pilot.press("tab")` 等が反応する（UI 非ブロック）
- [ ] `AICallError` を投げる fake agent で RichLog にエラー行が追記され、アプリは継続動作
- [ ] `submit_with_context(prompt, file_context=...)` で hermes に file_context が伝搬する（fake で受信引数検証）

## Implementation Notes

- `@work(thread=True)` 関数の中から UI を直接触るのは禁止。`self.app.call_from_thread(...)` で main thread に戻す。
- `on_input_submitted` の中で `event.input.value = ""` して入力欄クリア。
- RichLog は `markup=True` にすると Rich のマークアップが効く（`[bold cyan]...[/bold cyan]` 等）。
- AI 無効時の placeholder メッセージは AC-008 / AC-017 / NFR-201 を満たす表現を選ぶ。
- ターン履歴は `AIAgent.history` 経由で外部から見える（テストで検証）。RichLog は表示専用。
- `submit_with_context` は TASK-011 の AICommandPalette から呼ばれる。

## Files

- 新規: `src/agent_tsumiki/commands/widgets/ai_chat_panel.py`
- 新規: `tests/test_ai_chat_panel.py`
- 変更: `src/agent_tsumiki/commands/tui_app.py`（widget 統合）

## 関連要件

- FR-006, FR-008, FR-108, FR-202, FR-203, FR-205
- NFR-002, NFR-201
- AC-008, AC-013, AC-017, AC-018
