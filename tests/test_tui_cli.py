"""Tests for the `tui` Typer subcommand."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from aidd_fv.cli import app
from aidd_fv.commands import tui as tui_module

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
        # 🔵 Intent: タスク008 — TuiApp.__init__ 拡張に追従。
        # ai_config / config_path をキーワードで受け取り、テストから観測可能にする。
        ai_config: Any | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.root_path = root_path
        self.agent = agent
        self.show_hidden = show_hidden
        self.ai_config = ai_config
        self.config_path = config_path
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

    def fake_create_ai_agent(
        ai_config: Any | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        # 🔵 Intent: タスク005 拡張シグネチャに合わせた fake。
        # 旧 model 引数は model_override に対応する。
        captured["model"] = model_override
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

    def fake_create_ai_agent(
        ai_config: Any | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        # 🔵 Intent: タスク005 拡張シグネチャに合わせた fake。
        # 旧 model 引数は model_override に対応する。
        captured["model"] = model_override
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

    def fake_create_ai_agent(
        ai_config: Any | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        # 🔵 Intent: タスク005 拡張シグネチャに合わせた fake。
        # 旧 model 引数は model_override に対応する。
        captured["model"] = model_override
        captured["enabled"] = enabled
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    # 🔵 Intent: タスク007 案 A — `--model` 未指定時は model_override=None。
    # 旧仕様では DEFAULT_MODEL が渡っていたが、案 A 採用で None に変更。
    assert captured["model"] is None
    assert captured["enabled"] is True


def test_tui_custom_model_passed_to_factory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)

    captured: dict[str, Any] = {}

    def fake_create_ai_agent(
        ai_config: Any | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        # 🔵 Intent: タスク005 拡張シグネチャに合わせた fake。
        # 旧 model 引数は model_override に対応する。
        captured["model"] = model_override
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


# ---------------------------------------------------------------------------
# 🔵 タスク007: --ai-provider / --ai-base-url オプション追加 / load_config 連携
# ---------------------------------------------------------------------------


def _patch_create_ai_agent(
    monkeypatch: pytest.MonkeyPatch, captured: dict[str, Any]
) -> None:
    """🔵 Intent: タスク007 拡張シグネチャを captured dict に記録する fake。"""

    def fake_create_ai_agent(
        ai_config: Any | None = None,
        *,
        enabled: bool = True,
        provider_override: str | None = None,
        base_url_override: str | None = None,
        model_override: str | None = None,
    ) -> None:
        captured["ai_config"] = ai_config
        captured["enabled"] = enabled
        captured["provider_override"] = provider_override
        captured["base_url_override"] = base_url_override
        captured["model_override"] = model_override
        return None

    monkeypatch.setattr(tui_module, "create_ai_agent", fake_create_ai_agent)


def test_tui_help_lists_new_ai_options() -> None:
    # 🔵 Intent: タスク007 で追加された --ai-provider / --ai-base-url が --help に出る。
    result = runner.invoke(app, ["tui", "--help"])
    assert result.exit_code == 0
    output = result.stdout
    assert "--ai-provider" in output
    assert "--ai-base-url" in output


def test_tui_ai_provider_local_passes_provider_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(app, ["tui", "--ai-provider", "local", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["provider_override"] == "local"
    assert captured["base_url_override"] is None


def test_tui_ai_base_url_passes_base_url_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(
        app,
        ["tui", "--ai-base-url", "http://x:1/v1", str(tmp_path)],
    )

    assert result.exit_code == 0
    assert captured["base_url_override"] == "http://x:1/v1"
    assert captured["provider_override"] is None


def test_tui_no_ai_options_pass_none_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["provider_override"] is None
    assert captured["base_url_override"] is None


def test_tui_no_ai_flag_passes_enabled_false_with_new_options(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(app, ["tui", "--no-ai", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["enabled"] is False


def test_tui_default_model_passes_none_model_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 Intent: タスク007 案 A — `--model` 未指定なら model_override=None。
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["model_override"] is None


def test_tui_custom_model_passes_to_model_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    result = runner.invoke(app, ["tui", "--model", "openai/gpt-5", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["model_override"] == "openai/gpt-5"


def test_tui_load_config_warnings_emitted_to_stderr(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 Intent: load_config が警告を返したら stderr に出力されること。
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    fake_warnings = ["config.yaml 読み込み失敗、既定値で起動"]

    def fake_load_config() -> tuple[Any, list[str]]:
        from aidd_fv.services.config import AppConfig, CURRENT_VERSION

        cfg = AppConfig(
            version=CURRENT_VERSION,
            tree_width=None,
            right_width=None,
            right_visible=True,
            theme=None,
            ai=None,
        )
        return cfg, fake_warnings

    monkeypatch.setattr(tui_module, "load_config", fake_load_config)

    # 🔵 click 8.3+ では CliRunner は標準で stderr を分離する。
    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    assert "config.yaml 読み込み失敗、既定値で起動" in result.stderr


def test_tui_passes_ai_config_from_load_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 Intent: load_config から得た AppConfig.ai が create_ai_agent の
    # 第1引数 (ai_config) に渡る。
    monkeypatch.setattr(tui_module, "TuiApp", FakeTuiApp)
    captured: dict[str, Any] = {}
    _patch_create_ai_agent(monkeypatch, captured)

    from aidd_fv.services.config import (
        CURRENT_VERSION,
        AIConfig,
        AILocalConfig,
        AppConfig,
    )

    sentinel_ai = AIConfig(
        provider="local",
        local=AILocalConfig(base_url="http://sentinel:9/v1"),
    )

    def fake_load_config() -> tuple[AppConfig, list[str]]:
        cfg = AppConfig(
            version=CURRENT_VERSION,
            tree_width=None,
            right_width=None,
            right_visible=True,
            theme=None,
            ai=sentinel_ai,
        )
        return cfg, []

    monkeypatch.setattr(tui_module, "load_config", fake_load_config)

    result = runner.invoke(app, ["tui", str(tmp_path)])

    assert result.exit_code == 0
    assert captured["ai_config"] is sentinel_ai
