"""Tests for the `tui` Typer subcommand."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from agent_tsumiki.cli import app
from agent_tsumiki.commands import tui as tui_module

runner = CliRunner()


class FakeTuiApp:
    """🟡 monkeypatch で差し替えるテスト用ダミー."""

    instances: list[FakeTuiApp] = []

    def __init__(
        self,
        *,
        root_path: Path,
        agent: Any | None,
        show_hidden: bool,
    ) -> None:
        self.root_path = root_path
        self.agent = agent
        self.show_hidden = show_hidden
        self.run_called = False
        FakeTuiApp.instances.append(self)

    def run(self) -> None:
        self.run_called = True


@pytest.fixture(autouse=True)
def _reset_fake_instances() -> None:
    FakeTuiApp.instances = []


def test_tui_help_exit_code_zero() -> None:
    result = runner.invoke(app, ["tui", "--help"])
    assert result.exit_code == 0


def test_tui_help_lists_options() -> None:
    result = runner.invoke(app, ["tui", "--help"])
    assert result.exit_code == 0
    output = result.stdout
    assert "--model" in output
    assert "--no-ai" in output
    assert "--show-hidden" in output
    assert "PATH" in output


def test_tui_nonexistent_path_exits_with_code_2(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    result = runner.invoke(app, ["tui", str(missing)])
    assert result.exit_code == 2


def test_tui_invokes_tuiapp_with_propagated_args(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(model: str | None = None, *, enabled: bool = True) -> None:
        captured["model"] = model
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(app, ["tui", "--show-hidden", str(tmp_path)])

    assert result.exit_code == 0
    assert len(FakeTuiApp.instances) == 1
    instance = FakeTuiApp.instances[0]
    assert instance.run_called is True
    assert instance.root_path == tmp_path.resolve()
    assert instance.show_hidden is True
    assert instance.agent is None


def test_tui_no_ai_passes_enabled_false(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(model: str | None = None, *, enabled: bool = True) -> None:
        captured["model"] = model
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(app, ["tui", "--no-ai", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["enabled"] is False


def test_tui_default_model_passed_to_factory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(model: str | None = None, *, enabled: bool = True) -> None:
        captured["model"] = model
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["model"] == tui_module.DEFAULT_MODEL
    assert captured["enabled"] is True


def test_tui_custom_model_passed_to_factory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(model: str | None = None, *, enabled: bool = True) -> None:
        captured["model"] = model
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(app, ["tui", "--model", "openai/gpt-5", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["model"] == "openai/gpt-5"


def test_top_level_help_lists_tui() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "tui" in result.stdout
