"""Layout / smoke tests for the TuiApp skeleton (TASK-006)."""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import DirectoryTree, Footer, Header

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.ai_agent import AIErrorInfo, ChatTurn, FileContext

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


class FakeAgent:
    """Minimal AIAgent Protocol satisfier for tests."""

    def __init__(self) -> None:
        self._history: list[ChatTurn] = []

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
        return "ok"


async def test_tui_app_starts_and_has_header_and_footer(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        assert pilot.app.query_one(Header) is not None
        assert pilot.app.query_one(Footer) is not None


async def test_tui_app_has_three_pane_placeholders(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", DirectoryTree)
        view = pilot.app.query_one("#view", FileViewPane)
        git = pilot.app.query_one("#git", GitInfoPanel)
        ai = pilot.app.query_one("#ai", AIChatPanel)
        assert tree is not None
        assert view is not None
        assert git is not None
        assert ai is not None


async def test_tui_app_quit_binding_exits(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.press("ctrl+q")
        await pilot.pause()
    # After exit the pilot context manager closes cleanly.
    assert app.return_value is None


async def test_tui_app_ai_disabled_when_agent_none(tmp_path: Path) -> None:
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test():
        assert app.ai_enabled is False


async def test_tui_app_ai_enabled_when_agent_provided(tmp_path: Path) -> None:
    agent = FakeAgent()
    app = TuiApp(root_path=tmp_path, agent=agent, show_hidden=False)
    async with app.run_test():
        assert app.ai_enabled is True


def test_tui_app_bindings_include_required_keys() -> None:
    keys = {b.key for b in TuiApp.BINDINGS}
    assert "ctrl+s" in keys
    assert "ctrl+q" in keys
    assert "e" in keys
    assert "ctrl+r" in keys
    assert "ctrl+g" in keys
    assert "ctrl+a" in keys


def test_tui_app_init_accepts_keyword_args(tmp_path: Path) -> None:
    """Existing tui.py invokes TuiApp with kwargs; signature must support it."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=True)
    assert app.root_path == tmp_path
    assert app._agent is None
    assert app._show_hidden is True
