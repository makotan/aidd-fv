"""Tests for HelpScreen Save / Reset handlers (ai-settings-edit-ui task 007).

Save/Reset 押下から `config.yaml` 永続化と動的 agent 差し替えまでをカバーする。
"""

from __future__ import annotations

from dataclasses import astuple
from pathlib import Path
from typing import Any

import pytest
from textual.widgets import Button, Checkbox, Input, Static

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.help_screen import (
    AI_FORM_STATUS_INITIAL,
    HelpScreen,
)
from aidd_fv.services.ai_agent import AIAgent, AIErrorInfo, ChatTurn, FileContext
from aidd_fv.services.config import (
    AICloudConfig,
    AIConfig,
    AILocalConfig,
    AppConfig,
    load_config,
)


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
    """🔵 Intent: AIAgent Protocol を満たす最小フェイク。"""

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


def _make_app(tmp_path: Path, ai_config: AIConfig | None = None) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
        ai_config=ai_config,
        config_path=tmp_path / "aidd-fv" / "config.yaml",
    )


def _make_app_config(ai: AIConfig | None = None) -> AppConfig:
    return AppConfig(
        version=1,
        tree_width=22,
        right_width=18,
        right_visible=True,
        theme="textual-dark",
        ai=ai if ai is not None else AIConfig(),
    )


async def _push_help(
    app: TuiApp,
    pilot: Any,
    **kwargs: Any,
) -> HelpScreen:
    screen = HelpScreen(**kwargs)
    await app.push_screen(screen)
    await pilot.pause()
    return screen


def _set_form_values(
    screen: HelpScreen,
    *,
    base_url: str = "http://localhost:1234/v1",
    model: str = "saved-model",
    api_key: str = "",
    save_api_key: bool = False,
) -> None:
    """🔵 Intent: フォームの Input/Checkbox 値を一括設定する。"""
    screen.query_one("#ai-form-local-base-url", Input).value = base_url
    screen.query_one("#ai-form-local-model", Input).value = model
    screen.query_one("#ai-form-local-api-key", Input).value = api_key
    screen.query_one("#ai-form-save-api-key", Checkbox).value = save_api_key


def _mark_test_passed(screen: HelpScreen) -> None:
    """🔵 Intent: 直前の Test が成功した状態を擬似的に作る。

    `_apply_test_result` の成功分岐を真似て _test_ok_for_values と Save 有効化を
    セットする。呼び出し前に Input.Changed 等のイベントが drain 済みである
    必要がある (pilot.pause を直前に挟むこと)。
    """
    values = screen._current_form_values()
    screen._test_ok_for_values = astuple(values)
    screen._set_save_enabled(True)


async def _setup_and_mark_test_passed(
    pilot: Any,
    screen: HelpScreen,
    *,
    base_url: str = "http://localhost:1234/v1",
    model: str = "saved-model",
    api_key: str = "",
    save_api_key: bool = False,
) -> None:
    """🔵 Intent: フォーム値設定 → イベント drain → Test 成功状態化 を一括化。"""
    _set_form_values(
        screen,
        base_url=base_url,
        model=model,
        api_key=api_key,
        save_api_key=save_api_key,
    )
    await pilot.pause()
    _mark_test_passed(screen)
    await pilot.pause()


# ---------------------------------------------------------------------------
# Save 系テスト


async def test_save_calls_save_config_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 Test 成功直後の Save → save_config が 1 回呼ばれる。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    calls: list[AppConfig] = []

    import aidd_fv.commands.widgets.help_screen_save_reset as hs_mod

    real_save = hs_mod.save_config

    def _spy(cfg: AppConfig) -> None:
        calls.append(cfg)
        real_save(cfg)

    monkeypatch.setattr(hs_mod, "save_config", _spy)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        await _setup_and_mark_test_passed(
            pilot, screen, base_url="http://h/v1", model="m1"
        )
        screen._on_save_pressed()
        await pilot.pause()

    assert len(calls) == 1
    assert calls[0].ai is not None
    assert calls[0].ai.local.base_url == "http://h/v1"
    assert calls[0].ai.local.model == "m1"


async def test_save_yaml_contains_api_key_when_checked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 チェック ON で api_key 入力 → YAML に api_key が出力される。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        await _setup_and_mark_test_passed(
            pilot,
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="my-key",
            save_api_key=True,
        )
        screen._on_save_pressed()
        await pilot.pause()

    text = cfg_path.read_text(encoding="utf-8")
    assert "api_key" in text
    assert "my-key" in text


async def test_save_yaml_omits_api_key_when_unchecked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 チェック OFF で api_key 入力 → YAML から api_key キー省略。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        await _setup_and_mark_test_passed(
            pilot,
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="my-key",
            save_api_key=False,
        )
        screen._on_save_pressed()
        await pilot.pause()

    text = cfg_path.read_text(encoding="utf-8")
    assert "api_key" not in text
    assert "my-key" not in text


async def test_save_preserves_appconfig_non_ai_fields(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 Save 前後で version/tree_width/right_width/right_visible/theme は保持。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = AppConfig(
        version=1,
        tree_width=33,
        right_width=27,
        right_visible=True,
        theme="my-theme",
        ai=AIConfig(),
    )

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen, base_url="http://h/v1", model="m1", api_key="", save_api_key=False
        )
        await pilot.pause()
        _mark_test_passed(screen)
        await pilot.pause()
        screen._on_save_pressed()
        await pilot.pause()

    loaded, warnings = load_config()
    assert warnings == []
    assert loaded.version == 1
    assert loaded.tree_width == 33
    assert loaded.right_width == 27
    assert loaded.right_visible is True
    assert loaded.theme == "my-theme"
    assert loaded.ai is not None
    assert loaded.ai.local.model == "m1"


async def test_save_button_noop_when_test_not_passed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 _test_ok_for_values None/mismatch → Save no-op (save_config 未呼)。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    import aidd_fv.commands.widgets.help_screen_save_reset as hs_mod

    calls: list[AppConfig] = []
    monkeypatch.setattr(hs_mod, "save_config", lambda cfg: calls.append(cfg))

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        # Test 未実行のまま直接 _on_save_pressed を呼ぶ (Button は disabled だが防御)
        screen._on_save_pressed()
        await pilot.pause()

    assert calls == []


async def test_save_calls_replace_ai_agent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 Save 成功 → TuiApp.replace_ai_agent が呼ばれる。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    new_agent: AIAgent = FakeAgent(model="reborn")  # type: ignore[assignment]
    spy_create_calls: list[Any] = []

    def _spy_create(*args: Any, **kwargs: Any) -> AIAgent:
        spy_create_calls.append((args, kwargs))
        return new_agent

    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _spy_create, raising=False
    )

    received: list[AIAgent | None] = []
    original_set_agent = AIChatPanel.set_agent

    def _spy_set_agent(self: AIChatPanel, agent: AIAgent | None) -> None:
        received.append(agent)
        original_set_agent(self, agent)

    monkeypatch.setattr(AIChatPanel, "set_agent", _spy_set_agent)

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="reborn",
            api_key="",
            save_api_key=False,
        )
        _mark_test_passed(screen)
        screen._on_save_pressed()
        await pilot.pause()
        assert app._agent is new_agent

    assert received == [new_agent]
    assert len(spy_create_calls) == 1


async def test_save_session_api_key_kept_even_if_unchecked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 チェック OFF でも TuiApp._ai_config.local.api_key にランタイム値が残る。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="my-key",
            save_api_key=False,
        )
        _mark_test_passed(screen)
        screen._on_save_pressed()
        await pilot.pause()

        runtime_cfg: AIConfig | None = app._ai_config
        assert runtime_cfg is not None
        assert runtime_cfg.local.api_key == "my-key"


async def test_save_status_shows_saved_to_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 Save 成功時 status に Saved to <config_path>。生 api_key は含めない。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="my-key",
            save_api_key=False,
        )
        _mark_test_passed(screen)
        screen._on_save_pressed()
        await pilot.pause()

        status = screen.query_one("#ai-form-status", Static)
        text = str(status.render())
        assert "Saved" in text
        assert str(cfg_path) in text
        assert "my-key" not in text


async def test_save_app_config_none_falls_back_to_load_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 HelpScreen(app_config=None) でも load_config()[0] をベースに保存できる。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        (
            "version: 1\npanes:\n"
            "  tree_width: 30\n  right_width: 25\n  right_visible: true\n"
        ),
        encoding="utf-8",
    )

    app = _make_app(tmp_path, ai_config=AIConfig())

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=None
        )
        _set_form_values(
            screen, base_url="http://h/v1", model="m1", api_key="", save_api_key=False
        )
        await pilot.pause()
        _mark_test_passed(screen)
        await pilot.pause()
        screen._on_save_pressed()
        await pilot.pause()

    loaded, warnings = load_config()
    assert warnings == []
    # 既存 panes は保持される
    assert loaded.tree_width == 30
    assert loaded.right_width == 25
    assert loaded.right_visible is True
    # ai は更新される
    assert loaded.ai is not None
    assert loaded.ai.local.model == "m1"


async def test_save_failure_status_does_not_leak_api_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 NFR-004: save_config が OSError 時の status に生 api_key を含めない。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    import aidd_fv.commands.widgets.help_screen_save_reset as hs_mod

    def _raise(_cfg: AppConfig) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(hs_mod, "save_config", _raise)

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="my-secret-key",
            save_api_key=True,
        )
        _mark_test_passed(screen)
        screen._on_save_pressed()
        await pilot.pause()

        status = screen.query_one("#ai-form-status", Static)
        text = str(status.render())
        assert "my-secret-key" not in text
        assert "Save failed" in text or "failed" in text.lower()


async def test_help_screen_close_does_not_persist_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD F7: 編集中に ESC で閉じても config.yaml は変更されない。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(screen, base_url="http://h/v1", model="changed", api_key="")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()

    assert not cfg_path.exists()


# ---------------------------------------------------------------------------
# Reset 系テスト


async def test_reset_restores_initial_form_values(
    tmp_path: Path,
) -> None:
    """🔵 Reset で各フォーム値が _initial_ai_config に戻る。"""
    initial = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://localhost:1234/v1",
            model="initial-model",
            api_key="",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    app = _make_app(tmp_path, ai_config=initial)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(app, pilot, agent=None, ai_config=initial)
        _set_form_values(
            screen,
            base_url="http://x/v1",
            model="edited",
            api_key="edited-key",
            save_api_key=True,
        )
        await pilot.pause()
        screen._on_reset_pressed()
        await pilot.pause()

        assert (
            screen.query_one("#ai-form-local-base-url", Input).value
            == "http://localhost:1234/v1"
        )
        assert screen.query_one("#ai-form-local-model", Input).value == "initial-model"
        assert screen.query_one("#ai-form-local-api-key", Input).value == ""
        assert screen.query_one("#ai-form-save-api-key", Checkbox).value is False


async def test_reset_disables_save_and_clears_test_flag(
    tmp_path: Path,
) -> None:
    """🔵 Reset → Save disabled, _test_ok_for_values=None, status=テスト未実行。"""
    initial = AIConfig()
    app = _make_app(tmp_path, ai_config=initial)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(app, pilot, agent=None, ai_config=initial)
        _set_form_values(screen, base_url="http://x/v1", model="m", api_key="")
        _mark_test_passed(screen)
        await pilot.pause()
        screen._on_reset_pressed()
        await pilot.pause()

        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is True
        assert screen._test_ok_for_values is None
        status = screen.query_one("#ai-form-status", Static)
        assert AI_FORM_STATUS_INITIAL in str(status.render())


async def test_save_then_reset_returns_to_saved_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 Save 直後の Reset は Save 値に戻る (_initial_ai_config が更新される)。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    app = _make_app(tmp_path, ai_config=AIConfig())
    base_cfg = _make_app_config()

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help(
            app, pilot, agent=None, ai_config=AIConfig(), app_config=base_cfg
        )
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="saved-m",
            api_key="",
            save_api_key=False,
        )
        _mark_test_passed(screen)
        screen._on_save_pressed()
        await pilot.pause()

        # Save 後に編集 → Reset で Save 値に戻る
        screen.query_one("#ai-form-local-model", Input).value = "edited-after-save"
        await pilot.pause()
        screen._on_reset_pressed()
        await pilot.pause()

        assert screen.query_one("#ai-form-local-model", Input).value == "saved-m"
