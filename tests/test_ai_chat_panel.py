"""Tests for AIChatPanel (TASK-010).

AIChatPanel は右下ペインの RichLog + Input を束ねる Widget。
Enter で `@work(thread=True)` 経由で `AIAgent.chat()` を呼び、結果を RichLog
に追記する。`agent=None` のときは Input を disabled にし、注意メッセージを
RichLog に出す。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from rich.text import Text
from textual.widgets import Input, RichLog

from agent_tsumiki.commands.tui_app import TuiApp
from agent_tsumiki.commands.widgets.ai_chat_panel import AIChatPanel
from agent_tsumiki.services.ai_agent import (
    AICallError,
    ChatTurn,
    FileContext,
)


# ---------------------------------------------------------------------------
# Fakes


class FakeAgent:
    """🔵 AIAgent Protocol 互換のテスト用ダブル。"""

    def __init__(
        self,
        *,
        response: str = "fake-response",
        sleep_seconds: float = 0.0,
        raise_error: bool = False,
    ) -> None:
        self._response = response
        self._sleep_seconds = sleep_seconds
        self._raise_error = raise_error
        self._history: list[ChatTurn] = []
        self.chat_calls: list[dict[str, Any]] = []

    @property
    def model(self) -> str:
        return "fake/model"

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str:
        self.chat_calls.append(
            {
                "message": message,
                "file_context": file_context,
                "diff_context": diff_context,
            }
        )
        if self._sleep_seconds:
            time.sleep(self._sleep_seconds)
        if self._raise_error:
            raise AICallError("boom")
        self._history.append(ChatTurn(role="user", text=message))
        self._history.append(ChatTurn(role="assistant", text=self._response))
        return self._response


def _log_lines(panel: AIChatPanel) -> list[str]:
    """🔵 Intent: RichLog の lines バッファを plain string で返す。"""
    log = panel.query_one("#ai-log", RichLog)
    out: list[str] = []
    for line in log.lines:
        # `Strip` (textual) は __str__ で text を返す
        if hasattr(line, "text"):
            out.append(line.text)
        elif isinstance(line, Text):
            out.append(line.plain)
        else:
            out.append(str(line))
    return out


async def _wait_for(
    pilot: Any, predicate: Any, timeout: float = 3.0, interval: float = 0.05
) -> bool:
    """🔵 Worker 完了など非同期条件のポーリング待機。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        await pilot.pause(interval)
    return predicate()


# ---------------------------------------------------------------------------
# RichLog rendering / Input flow


async def test_enter_appends_user_and_ai_lines(tmp_path: Path) -> None:
    agent = FakeAgent(response="hello, world")
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()
        inp.value = "hi"
        # Enter で submit
        await pilot.press("enter")
        ok = await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        assert ok
        # worker 結果が RichLog に届くまで待つ
        await _wait_for(
            pilot,
            lambda: any("hello, world" in line for line in _log_lines(panel)),
        )
        lines = _log_lines(panel)
        assert any("hi" in line for line in lines)
        assert any("hello, world" in line for line in lines)


async def test_empty_input_is_ignored(tmp_path: Path) -> None:
    agent = FakeAgent()
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()
        # 空文字 (空白のみ含む) を投入
        inp.value = "   "
        await pilot.press("enter")
        await pilot.pause()
        await pilot.pause()
        assert agent.chat_calls == []
        assert _log_lines(panel) == []


async def test_agent_none_disables_input_and_shows_message(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is True
        lines = _log_lines(panel)
        assert any("AI disabled" in line for line in lines)


async def test_agent_none_no_chat_call(tmp_path: Path) -> None:
    """`agent=None` で Input は disabled だが、明示的に値を設定 + enter を送っても
    chat() は呼ばれない (panel._agent が None のため early return)."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        # disabled を強制的に解除し submit を試みる (regression guard)
        inp = panel.query_one("#ai-input", Input)
        inp.disabled = False
        inp.focus()
        await pilot.pause()
        inp.value = "hi"
        await pilot.press("enter")
        await pilot.pause()
        # agent が None なので chat 呼び出し経路がない
        # → RichLog に user 行も追加されない
        lines = _log_lines(panel)
        assert all("> hi" not in line for line in lines)


async def test_history_grows_in_user_assistant_order(tmp_path: Path) -> None:
    agent = FakeAgent(response="resp")
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()

        for msg in ("first", "second"):
            inp.value = msg
            await pilot.press("enter")
            await _wait_for(
                pilot, lambda m=msg: any(c["message"] == m for c in agent.chat_calls)
            )
            await _wait_for(pilot, lambda: len(agent.history) >= 0)

        # assistant 応答が 2 回返るまで待つ
        await _wait_for(pilot, lambda: len(agent.history) >= 4)
        roles = [t.role for t in agent.history]
        assert roles == ["user", "assistant", "user", "assistant"]
        assert agent.history[0].text == "first"
        assert agent.history[2].text == "second"


async def test_ui_remains_responsive_during_slow_chat(tmp_path: Path) -> None:
    """fake agent が `time.sleep(0.5)` で擬似遅延しても、その間に他の操作が
    効く（UI 非ブロック）ことを確認する。"""
    agent = FakeAgent(response="late", sleep_seconds=0.5)
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()
        inp.value = "slow"
        start = time.monotonic()
        await pilot.press("enter")
        # 遅延中に keypress が処理されることを確認
        await pilot.pause()
        elapsed = time.monotonic() - start
        # Enter から戻るまで 0.5s ブロックしない (worker thread のため)
        assert elapsed < 0.4
        # 最終的には完了する
        await _wait_for(
            pilot, lambda: any("late" in line for line in _log_lines(panel))
        )


async def test_ai_call_error_renders_error_line(tmp_path: Path) -> None:
    agent = FakeAgent(raise_error=True)
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()
        inp.value = "trigger"
        await pilot.press("enter")
        await _wait_for(
            pilot, lambda: any("error" in line.lower() for line in _log_lines(panel))
        )
        lines = _log_lines(panel)
        assert any("error" in line.lower() and "boom" in line for line in lines)
        # アプリは継続動作する: Input がまだ存在し、再投入できる
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is False


async def test_submit_with_context_passes_file_context(tmp_path: Path) -> None:
    agent = FakeAgent(response="ok")
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        fc = FileContext(path="a.py", content_excerpt="print('x')")
        panel.submit_with_context("explain", file_context=fc, diff_context="diff-data")
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        call = agent.chat_calls[0]
        assert call["message"] == "explain"
        assert call["file_context"] is fc
        assert call["diff_context"] == "diff-data"


async def test_submit_with_context_noop_when_agent_none(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        # 例外を出さず no-op であること
        panel.submit_with_context("x", file_context=None, diff_context=None)
        await pilot.pause()
        # AI disabled 行のみで他のエントリがないこと
        lines = _log_lines(panel)
        assert all("> x" not in line for line in lines)
