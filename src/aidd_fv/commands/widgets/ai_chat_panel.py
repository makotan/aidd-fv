"""AIChatPanel: Right-bottom widget binding RichLog + Input to AIAgent (TASK-010).

🔵 Intent: 右下ペインの会話履歴 RichLog と Input を束ね、`@work(thread=True)` で
`AIAgent.chat()` を呼び出して結果を RichLog に追記する。`agent=None` のときは
Input を disabled にし、注意メッセージを RichLog に表示する。
"""

from __future__ import annotations

from textual import work
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Input, RichLog

from aidd_fv.services.ai_agent import (
    AIAgent,
    AICallError,
    FileContext,
)


class AIChatPanel(Widget):
    """🔵 Intent: 右下ペイン。RichLog で履歴、Input で送信。AI 無効時は disabled。"""

    def __init__(
        self,
        *,
        agent: AIAgent | None,
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: agent を保持。None なら AI 無効モード。
        super().__init__(id=id)
        self._agent = agent

    # 🔵 Intent: RichLog (履歴) + Input (入力) の縦並び。AI 無効時は Input を
    # disabled + 注意 placeholder にする。
    def compose(self) -> ComposeResult:
        yield RichLog(id="ai-log", wrap=True, markup=True)
        if self._agent is None:
            yield Input(
                placeholder="AI disabled - set ANTHROPIC_API_KEY etc.",
                disabled=True,
                id="ai-input",
            )
        else:
            yield Input(placeholder="Ask the AI...", id="ai-input")

    # 🔵 Intent: AI 無効時に注意メッセージを RichLog に出す（AC-008/AC-017）。
    # 加えて、agent が直近エラー (last_error) を保持していれば、起動時に
    # 短縮表示する (TASK-009 / PRD §3.1 FR-04)。
    def on_mount(self) -> None:
        if self._agent is None:
            log = self.query_one("#ai-log", RichLog)
            log.write("[dim]AI disabled. Set an API key and restart.[/dim]")
            return
        # 🔵 Intent: 直近エラー情報が残っていればワンライナーで提示する。
        # 既存挙動は維持しつつ、ユーザーへ前回失敗の文脈を返す目的。
        last_err = self._agent.last_error
        if last_err is not None:
            log = self.query_one("#ai-log", RichLog)
            log.write(
                f"[dim]last error: {last_err.message} ({last_err.timestamp})[/dim]"
            )

    # 🔵 Intent: Input.Submitted を捕捉し、空文字 / agent=None は no-op で抜ける。
    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text or self._agent is None:
            return
        event.input.value = ""
        self._submit(text)

    # 🔵 Intent: ユーザー入力を RichLog に出してから worker で AI 呼出。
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

    # 🔵 Intent: thread worker で AIAgent.chat を呼ぶ（NFR-002 UI 非ブロック）。
    # main thread への戻しは call_from_thread で行う。
    @work(thread=True, exclusive=False)
    def _call_agent_worker(self, text: str) -> None:
        agent = self._agent
        assert agent is not None
        try:
            response = agent.chat(text)
        except AICallError as exc:
            self.app.call_from_thread(self._append_error, str(exc))
            return
        self.app.call_from_thread(self._append_ai, response)

    # 🔵 Intent: HelpScreen Save 後の TuiApp.replace_ai_agent() から呼ばれる
    # 外部 API (PRD F4 / §5.3)。稼働中の AIAgent をメインスレッドから差し替え、
    # Input の disabled / placeholder を再構築 + RichLog に reload 行を追記する。
    # 進行中 worker の制御は責務外 (呼び元が必要なら別途対応)。
    def set_agent(self, agent: AIAgent | None) -> None:
        """🔵 Intent: 稼働中の AIAgent を差し替える (メインスレッド限定)。

        - agent is None: Input.disabled=True, placeholder="AI disabled - set
          ANTHROPIC_API_KEY etc."
        - agent あり:    Input.disabled=False, placeholder="Ask the AI..."
        どちらの場合も RichLog に `[dim]AI agent reloaded[/dim]` を追記する。
        """
        self._agent = agent
        inp = self.query_one("#ai-input", Input)
        if agent is None:
            inp.disabled = True
            inp.placeholder = "AI disabled - set ANTHROPIC_API_KEY etc."
        else:
            inp.disabled = False
            inp.placeholder = "Ask the AI..."
        log = self.query_one("#ai-log", RichLog)
        log.write("[dim]AI agent reloaded[/dim]")

    # 🔵 Intent: AICommandPalette (TASK-011) から呼ばれる外部 API。
    # file_context / diff_context を AIAgent.chat に伝搬する。
    def submit_with_context(
        self,
        prompt: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> None:
        if self._agent is None:
            return
        self._append_user(prompt)
        self._call_agent_worker_with_context(prompt, file_context, diff_context)

    @work(thread=True, exclusive=False)
    def _call_agent_worker_with_context(
        self,
        prompt: str,
        file_ctx: FileContext | None,
        diff_ctx: str | None,
    ) -> None:
        agent = self._agent
        assert agent is not None
        try:
            response = agent.chat(
                prompt,
                file_context=file_ctx,
                diff_context=diff_ctx,
            )
        except AICallError as exc:
            self.app.call_from_thread(self._append_error, str(exc))
            return
        self.app.call_from_thread(self._append_ai, response)
