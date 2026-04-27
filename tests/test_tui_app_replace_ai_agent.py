"""Tests for TuiApp.replace_ai_agent (ai-settings-edit-ui task 003).

🔵 PRD F4 / F5 / §5.3: Save 後の動的 agent 差し替え経路。
- create_ai_agent(self._ai_config, enabled=True) で再生成 (CLI override 無し)
- self._agent と AIChatPanel._agent を差し替える
- AIChatPanel 未マウントでもクラッシュしない
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.services.ai_agent import AIAgent, AIErrorInfo, ChatTurn, FileContext
from aidd_fv.services.config import AIConfig

pytestmark = pytest.mark.xdist_group("textual_tui_app_g")


# ---------------------------------------------------------------------------
# Fakes


class FakeFileIO:
    def read_text(self, path: Path) -> Any:
        from aidd_fv.services.file_io import FileContent

        return FileContent(
            path=path, content="", newline="\n", size=0, language_hint=None
        )

    def write_text(self, path: Path, content: str, newline: str) -> None:
        pass

    def launch_editor(self, path: Path) -> int:
        return 0


class FakeGitInfo:
    def is_git_repo(self, cwd: Path) -> bool:
        return False

    def get_branch(self, cwd: Path) -> str:
        return "main"

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(self, cwd: Path, path: Path) -> str:
        return ""

    def get_status(self, cwd: Path) -> Any:
        from aidd_fv.services.git_info import GitStatus

        return GitStatus(branch="main", status_short="")


class FakeAgent:
    """🔵 AIAgent Protocol を満たす最小 fake。"""

    def __init__(self, model: str = "fake/model") -> None:
        self._model = model
        self._history: list[ChatTurn] = []

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str:
        return "ok"

    @property
    def model(self) -> str:
        return self._model

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

    @property
    def provider(self) -> str:
        return "local"

    @property
    def base_url(self) -> str | None:
        return None

    @property
    def last_error(self) -> AIErrorInfo | None:
        return None


def _make_app(
    tmp_path: Path,
    *,
    ai_config: AIConfig | None = None,
) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
        ai_config=ai_config,
    )


# ---------------------------------------------------------------------------
# create_ai_agent 呼出を捕捉する monkeypatch ヘルパ


class _Spy:
    def __init__(self, return_value: AIAgent | None) -> None:
        self.return_value = return_value
        self.calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def __call__(self, *args: Any, **kwargs: Any) -> AIAgent | None:
        self.calls.append((args, kwargs))
        return self.return_value


# ---------------------------------------------------------------------------
# Tests


async def test_replace_ai_agent_calls_create_ai_agent_without_overrides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 create_ai_agent(self._ai_config, enabled=True) が override 無しで呼ばれる。"""
    cfg = AIConfig()
    new_agent: AIAgent = FakeAgent(model="new/model")  # type: ignore[assignment]
    spy = _Spy(new_agent)
    # 🔵 tui_app モジュール内の create_ai_agent を差し替える
    monkeypatch.setattr("aidd_fv.commands.tui_app.create_ai_agent", spy, raising=False)

    app = _make_app(tmp_path, ai_config=cfg)
    async with app.run_test() as pilot:
        await pilot.pause()
        app.replace_ai_agent()
        await pilot.pause()

    assert len(spy.calls) == 1
    args, kwargs = spy.calls[0]
    # 🔵 ai_config は positional または kw のどちらでも許容するため両方チェック
    if args:
        assert args[0] is cfg
    else:
        assert kwargs.get("ai_config") is cfg
    assert kwargs.get("enabled") is True
    # 🔵 CLI override は渡されない (None もしくは未指定)
    assert kwargs.get("provider_override") is None
    assert kwargs.get("base_url_override") is None
    assert kwargs.get("model_override") is None


async def test_replace_ai_agent_swaps_self_agent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 self._agent が新インスタンスに差し替わる。"""
    new_agent: AIAgent = FakeAgent(model="swapped/model")  # type: ignore[assignment]
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _Spy(new_agent), raising=False
    )

    app = _make_app(tmp_path, ai_config=AIConfig())
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app._agent is None
        app.replace_ai_agent()
        await pilot.pause()
        assert app._agent is new_agent


async def test_replace_ai_agent_calls_chat_panel_set_agent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 AIChatPanel.set_agent が新 agent で呼ばれる。"""
    new_agent: AIAgent = FakeAgent(model="for-panel")  # type: ignore[assignment]
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _Spy(new_agent), raising=False
    )

    received: list[AIAgent | None] = []
    original_set_agent = AIChatPanel.set_agent

    def _spy_set_agent(self: AIChatPanel, agent: AIAgent | None) -> None:
        received.append(agent)
        original_set_agent(self, agent)

    monkeypatch.setattr(AIChatPanel, "set_agent", _spy_set_agent)

    app = _make_app(tmp_path, ai_config=AIConfig())
    async with app.run_test() as pilot:
        await pilot.pause()
        app.replace_ai_agent()
        await pilot.pause()

    assert received == [new_agent]


async def test_replace_ai_agent_passes_none_when_create_returns_none(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 create_ai_agent が None を返す場合 set_agent(None) が呼ばれる。"""
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _Spy(None), raising=False
    )

    received: list[AIAgent | None] = []
    original_set_agent = AIChatPanel.set_agent

    def _spy_set_agent(self: AIChatPanel, agent: AIAgent | None) -> None:
        received.append(agent)
        original_set_agent(self, agent)

    monkeypatch.setattr(AIChatPanel, "set_agent", _spy_set_agent)

    app = _make_app(tmp_path, ai_config=AIConfig(provider="cloud"))
    async with app.run_test() as pilot:
        await pilot.pause()
        app.replace_ai_agent()
        await pilot.pause()
        assert app._agent is None

    assert received == [None]


def test_replace_ai_agent_without_mounted_chat_panel_does_not_crash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 AIChatPanel が未マウント状態でも replace_ai_agent はクラッシュしない。"""
    new_agent: AIAgent = FakeAgent(model="no-panel")  # type: ignore[assignment]
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _Spy(new_agent), raising=False
    )

    app = _make_app(tmp_path, ai_config=AIConfig())
    # 🔵 run_test を経由せず compose 前の状態で呼ぶ。_try_query は None を返す。
    app.replace_ai_agent()
    assert app._agent is new_agent


async def test_replace_ai_agent_with_none_ai_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 self._ai_config is None のとき create_ai_agent(None, enabled=True)。"""
    new_agent: AIAgent = FakeAgent(model="default")  # type: ignore[assignment]
    spy = _Spy(new_agent)
    monkeypatch.setattr("aidd_fv.commands.tui_app.create_ai_agent", spy, raising=False)

    app = _make_app(tmp_path, ai_config=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        app.replace_ai_agent()
        await pilot.pause()

    assert len(spy.calls) == 1
    args, kwargs = spy.calls[0]
    if args:
        assert args[0] is None
    else:
        assert kwargs.get("ai_config") is None
    assert kwargs.get("enabled") is True
