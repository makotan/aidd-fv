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

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.services.ai_agent import (
    AICallError,
    AIErrorInfo,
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
        last_error: AIErrorInfo | None = None,
    ) -> None:
        self._response = response
        self._sleep_seconds = sleep_seconds
        self._raise_error = raise_error
        self._history: list[ChatTurn] = []
        self.chat_calls: list[dict[str, Any]] = []
        self._last_error = last_error

    @property
    def last_error(self) -> AIErrorInfo | None:
        return self._last_error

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


# ---------------------------------------------------------------------------
# last_error mount-time rendering (TASK-009)


async def test_on_mount_no_last_error_does_not_render_extra_line(
    tmp_path: Path,
) -> None:
    """🔵 agent.last_error is None のとき、起動時に追加メッセージは出ない."""
    agent = FakeAgent(last_error=None)
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        lines = _log_lines(panel)
        # AI disabled も last error も出ない
        assert all("AI disabled" not in line for line in lines)
        assert all("last error" not in line for line in lines)


async def test_on_mount_with_last_error_renders_short_summary(
    tmp_path: Path,
) -> None:
    """🔵 agent.last_error がある時、`last error: <message> (<timestamp>)` が
    1 行表示される."""
    err = AIErrorInfo(message="boom", timestamp="2026-04-27T00:00:00+00:00")
    agent = FakeAgent(last_error=err)
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        lines = _log_lines(panel)
        matched = [
            line
            for line in lines
            if "last error" in line
            and "boom" in line
            and "2026-04-27T00:00:00+00:00" in line
        ]
        assert len(matched) == 1


# ---------------------------------------------------------------------------
# set_agent (PRD F4 / §5.3) — 動的差し替え


async def test_set_agent_none_disables_input_and_appends_reload_line(
    tmp_path: Path,
) -> None:
    """🔵 set_agent(None) で Input が disabled、placeholder が AI disabled 用、
    RichLog 末尾に "AI agent reloaded" が追記される."""
    agent = FakeAgent()
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        panel.set_agent(None)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is True
        assert inp.placeholder == "AI disabled - set ANTHROPIC_API_KEY etc."
        lines = _log_lines(panel)
        assert any("AI agent reloaded" in line for line in lines)
        # 末尾行に含まれていること
        assert "AI agent reloaded" in lines[-1]


async def test_set_agent_actual_enables_input_and_appends_reload_line(
    tmp_path: Path,
) -> None:
    """🔵 set_agent(<実体>) で Input が enabled、placeholder が "Ask the AI..."、
    RichLog に "AI agent reloaded" が追記される."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        new_agent = FakeAgent()
        panel.set_agent(new_agent)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is False
        assert inp.placeholder == "Ask the AI..."
        lines = _log_lines(panel)
        assert any("AI agent reloaded" in line for line in lines)
        assert panel._agent is new_agent


async def test_set_agent_toggle_updates_input_state(tmp_path: Path) -> None:
    """🔵 None → 実体 の連続切替で Input 状態と placeholder が正しく更新される."""
    app = TuiApp(root_path=tmp_path, agent=FakeAgent(), show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        panel.set_agent(None)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is True
        assert inp.placeholder == "AI disabled - set ANTHROPIC_API_KEY etc."
        new_agent = FakeAgent()
        panel.set_agent(new_agent)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is False
        assert inp.placeholder == "Ask the AI..."
        assert panel._agent is new_agent


async def test_set_agent_updates_internal_agent_reference(tmp_path: Path) -> None:
    """🔵 set_agent 後、後続の submit が新しい agent を参照する."""
    old_agent = FakeAgent(response="old")
    app = TuiApp(root_path=tmp_path, agent=old_agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        new_agent = FakeAgent(response="new")
        panel.set_agent(new_agent)
        await pilot.pause()
        inp = panel.query_one("#ai-input", Input)
        inp.focus()
        await pilot.pause()
        inp.value = "ping"
        await pilot.press("enter")
        await _wait_for(pilot, lambda: len(new_agent.chat_calls) >= 1)
        assert len(new_agent.chat_calls) == 1
        assert old_agent.chat_calls == []


async def test_set_agent_same_agent_twice_does_not_crash(tmp_path: Path) -> None:
    """🔵 同じ agent を 2 回 set_agent してもクラッシュせず、
    RichLog に reload 行が 2 行追記される."""
    agent = FakeAgent()
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        panel.set_agent(agent)
        panel.set_agent(agent)
        await pilot.pause()
        lines = _log_lines(panel)
        reload_lines = [line for line in lines if "AI agent reloaded" in line]
        assert len(reload_lines) == 2


async def test_on_mount_with_last_error_does_not_raise_for_minimal_agent(
    tmp_path: Path,
) -> None:
    """🔵 last_error property のみ実装した最小モックでも例外を起こさない."""

    class MinimalAgent:
        @property
        def model(self) -> str:
            return "min/agent"

        @property
        def history(self) -> list[ChatTurn]:
            return []

        @property
        def last_error(self) -> AIErrorInfo | None:
            return AIErrorInfo(message="m", timestamp="t")

        def chat(
            self,
            message: str,
            *,
            file_context: FileContext | None = None,
            diff_context: str | None = None,
        ) -> str:
            return ""

    app = TuiApp(root_path=tmp_path, agent=MinimalAgent(), show_hidden=False)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(AIChatPanel)
        await pilot.pause()
        lines = _log_lines(panel)
        assert any(
            "last error" in line and "m" in line and "t" in line for line in lines
        )
