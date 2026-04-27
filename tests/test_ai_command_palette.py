"""Tests for AICommandPalette (TASK-011).

`Ctrl+A` で `AICommandPalette` (ModalScreen) を開き、3 種のプリセット
(ファイル要約 / diff 説明 / 修正提案) を選択するフロー。
選択後に AIChatPanel.submit_with_context が
正しい file_context / diff_context で呼ばれることを検証する。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from textual.widgets import Button

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.ai_command_palette import (
    PRESETS,
    AICommandPalette,
)
from aidd_fv.services.ai_agent import (
    AIErrorInfo,
    ChatTurn,
    FileContext,
)
from aidd_fv.services.file_io import (
    BinaryFileError,
    FileContent,
    FileTooLargeError,
)


# ---------------------------------------------------------------------------
# Fakes


class FakeAgent:
    """🔵 AIAgent Protocol 互換のテスト用ダブル。"""

    def __init__(self, *, response: str = "ok") -> None:
        self._response = response
        self._history: list[ChatTurn] = []
        self.chat_calls: list[dict[str, Any]] = []

    @property
    def model(self) -> str:
        return "fake/model"

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

    # 🔵 TASK-009: AIChatPanel.on_mount が agent.last_error を参照するため追加。
    @property
    def last_error(self) -> AIErrorInfo | None:
        return None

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
        self._history.append(ChatTurn(role="user", text=message))
        self._history.append(ChatTurn(role="assistant", text=self._response))
        return self._response


class FakeFileIO:
    """🔵 FileIOService Protocol 互換のテスト用ダブル。"""

    def __init__(
        self,
        *,
        content_map: dict[Path, FileContent] | None = None,
        error_map: dict[Path, Exception] | None = None,
    ) -> None:
        self._content_map = content_map or {}
        self._error_map = error_map or {}
        self.read_calls: list[Path] = []

    def read_text(self, path: Path) -> FileContent:
        self.read_calls.append(path)
        if path in self._error_map:
            raise self._error_map[path]
        if path in self._content_map:
            return self._content_map[path]
        return FileContent(
            path=path,
            content="",
            newline="\n",
            size=0,
            language_hint=None,
        )

    def write_text(self, path: Path, content: str, newline: str) -> None:
        pass

    def launch_editor(self, path: Path) -> int:
        return 0


class FakeGitInfo:
    """🔵 GitInfoService Protocol 互換のテスト用ダブル。"""

    def __init__(
        self,
        *,
        diff_text: str = "",
        is_repo: bool = True,
    ) -> None:
        self._diff_text = diff_text
        self._is_repo = is_repo
        self.diff_calls: list[tuple[Path, Path | None]] = []

    def is_git_repo(self, cwd: Path) -> bool:
        return self._is_repo

    def get_branch(self, cwd: Path) -> str:
        return "main"

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(self, cwd: Path, path: Path) -> str:
        self.diff_calls.append((cwd, path))
        return self._diff_text

    def get_status(self, cwd: Path) -> Any:
        from aidd_fv.services.git_info import GitStatus

        return GitStatus(branch="main", status_short="")


def _make_content(path: Path, text: str) -> FileContent:
    return FileContent(
        path=path,
        content=text,
        newline="\n",
        size=len(text.encode("utf-8")),
        language_hint=None,
    )


async def _wait_for(
    pilot: Any, predicate: Any, timeout: float = 3.0, interval: float = 0.05
) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        await pilot.pause(interval)
    return predicate()


# ---------------------------------------------------------------------------
# Tests


async def test_ctrl_a_opens_palette(tmp_path: Path) -> None:
    agent = FakeAgent()
    fio = FakeFileIO()
    git = FakeGitInfo()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=git,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        before = len(app.screen_stack)
        await pilot.press("ctrl+a")
        await pilot.pause()
        # 新しい screen が push されている
        assert len(app.screen_stack) == before + 1
        assert isinstance(app.screen, AICommandPalette)


async def test_palette_has_three_preset_buttons(tmp_path: Path) -> None:
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, AICommandPalette)
        ids = {b.id for b in screen.query(Button)}
        assert "preset-summary" in ids
        assert "preset-diff" in ids
        assert "preset-fix" in ids
        assert len(PRESETS) == 3


async def test_summary_preset_calls_agent_with_file_context(tmp_path: Path) -> None:
    target = tmp_path / "a.py"
    target.write_text("print('x')\n")
    fio = FakeFileIO(content_map={target: _make_content(target, "print('x')\n")})
    agent = FakeAgent(response="summary-result")
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        # summary ボタンを直接押下
        button = app.screen.query_one("#preset-summary", Button)
        button.press()
        await pilot.pause()
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        call = agent.chat_calls[0]
        assert "要約" in call["message"]
        assert call["file_context"] is not None
        assert isinstance(call["file_context"], FileContext)
        assert call["file_context"].path == str(target)
        assert "print('x')" in call["file_context"].content_excerpt


async def test_diff_preset_calls_agent_with_diff_context(tmp_path: Path) -> None:
    target = tmp_path / "a.py"
    target.write_text("print('x')\n")
    fio = FakeFileIO(content_map={target: _make_content(target, "print('x')\n")})
    diff_text = "diff --git a/a.py b/a.py\n@@ -1 +1 @@\n-old\n+new\n"
    git = FakeGitInfo(diff_text=diff_text)
    agent = FakeAgent(response="diff-result")
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=git,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-diff", Button)
        button.press()
        await pilot.pause()
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        call = agent.chat_calls[0]
        assert "diff" in call["message"] or "意図" in call["message"]
        # 切り詰め関数は splitlines+join で改行を正規化するので
        # trailing newline は失われる可能性がある。中身の同等性のみ検証。
        assert call["diff_context"] is not None
        assert "diff --git a/a.py b/a.py" in call["diff_context"]
        assert "+new" in call["diff_context"]


async def test_fix_preset_includes_diff_format_instruction(tmp_path: Path) -> None:
    target = tmp_path / "a.py"
    target.write_text("print('x')\n")
    fio = FakeFileIO(content_map={target: _make_content(target, "print('x')\n")})
    agent = FakeAgent(response="fix-result")
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-fix", Button)
        button.press()
        await pilot.pause()
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        call = agent.chat_calls[0]
        assert "diff" in call["message"]
        assert call["file_context"] is not None


async def test_ctrl_a_noop_when_agent_none(tmp_path: Path) -> None:
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        before = len(app.screen_stack)
        await pilot.press("ctrl+a")
        await pilot.pause()
        # screen stack に増えない
        assert len(app.screen_stack) == before
        assert not isinstance(app.screen, AICommandPalette)


async def test_summary_with_no_path_shows_error(tmp_path: Path) -> None:
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        # current_path is None
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-summary", Button)
        button.press()
        await pilot.pause()
        # agent.chat は呼ばれない
        assert agent.chat_calls == []
        # AIChatPanel の RichLog にエラー行があること
        chat = app.query_one(AIChatPanel)
        from textual.widgets import RichLog

        log = chat.query_one("#ai-log", RichLog)
        out: list[str] = []
        for line in log.lines:
            text_attr = getattr(line, "text", None)
            if text_attr is not None:
                out.append(text_attr)
            else:
                out.append(str(line))
        assert any("No file selected" in s for s in out)


async def test_escape_dismisses_palette(tmp_path: Path) -> None:
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        assert isinstance(app.screen, AICommandPalette)
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, AICommandPalette)


async def test_file_too_large_returns_none_no_chat(tmp_path: Path) -> None:
    target = tmp_path / "big.py"
    target.write_text("x")
    fio = FakeFileIO(error_map={target: FileTooLargeError(target, 9_999_999)})
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-summary", Button)
        button.press()
        await pilot.pause()
        # FileTooLargeError 経路で file_context が None になり
        # current_path はあるがコンテキスト構築失敗で chat 呼ばれない
        assert agent.chat_calls == []


async def test_binary_file_returns_none_no_chat(tmp_path: Path) -> None:
    target = tmp_path / "bin.dat"
    target.write_bytes(b"\x00\x01")
    fio = FakeFileIO(error_map={target: BinaryFileError(target)})
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-summary", Button)
        button.press()
        await pilot.pause()
        assert agent.chat_calls == []


async def test_diff_context_truncated_by_max_lines(tmp_path: Path) -> None:
    """DIFF_EXCERPT_MAX_LINES を超える diff は切り詰められる。"""
    target = tmp_path / "a.py"
    target.write_text("x")
    fio = FakeFileIO(content_map={target: _make_content(target, "x")})
    # 大量 diff を生成
    big_diff = "\n".join(f"+ line {i}" for i in range(5000))
    git = FakeGitInfo(diff_text=big_diff)
    agent = FakeAgent()
    app = TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=fio,
        git=git,
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        await pilot.press("ctrl+a")
        await pilot.pause()
        button = app.screen.query_one("#preset-diff", Button)
        button.press()
        await pilot.pause()
        await _wait_for(pilot, lambda: len(agent.chat_calls) >= 1)
        call = agent.chat_calls[0]
        diff_ctx = call["diff_context"]
        assert diff_ctx is not None
        # 切り詰め閾値以内に収まっている
        assert diff_ctx.count("\n") <= TuiApp.DIFF_EXCERPT_MAX_LINES + 5
