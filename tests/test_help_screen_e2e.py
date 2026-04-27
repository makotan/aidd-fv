"""End-to-end Pilot integration tests for HelpScreen AI settings editing.

🔵 ai-settings-edit-ui task 008: タスク 001-007 を組み合わせたユーザーフロー
全体を `textual.pilot` で検証する。

PRD 参照: §5.4 (ユーザーフロー) / §10 (成功の指標) / F4 / F5 / F7 / NFR-004。
"""

from __future__ import annotations

import time
from dataclasses import astuple
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from textual.widgets import Button, Checkbox, Input, RichLog, Static, TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.ai_chat_panel import AIChatPanel
from aidd_fv.commands.widgets.help_screen import (
    AI_FORM_STATUS_INITIAL,
    HelpScreen,
)
from aidd_fv.services.ai_agent import (
    AIAgent,
    AIErrorInfo,
    ChatTurn,
    FileContext,
)
from aidd_fv.services.config import (
    AICloudConfig,
    AIConfig,
    AILocalConfig,
    AppConfig,
)

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


# ---------------------------------------------------------------------------
# Fakes (test_help_screen_save.py / test_tui_app_help.py から流用)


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
    """🔵 AIAgent Protocol を満たす最小フェイク (Save 後の再生成 agent 用)。"""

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
        return "http://h/v1"

    @property
    def last_error(self) -> AIErrorInfo | None:
        return None


# ---------------------------------------------------------------------------
# Helpers


def _make_app(
    tmp_path: Path,
    *,
    ai_config: AIConfig | None = None,
    agent: AIAgent | None = None,
) -> TuiApp:
    """🔵 Intent: テスト用 TuiApp 構築 (FakeFileIO/FakeGitInfo + tmp config_path)。"""
    return TuiApp(
        root_path=tmp_path,
        agent=agent,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
        ai_config=ai_config if ai_config is not None else AIConfig(),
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


def _patch_urlopen_ok() -> Any:
    """🔵 Intent: status=200 を返す urlopen mock を作る patch コンテキスト。"""
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.__enter__ = lambda self: self
    mock_resp.__exit__ = lambda self, *a: None
    return patch(
        "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
        return_value=mock_resp,
    )


def _set_form_values(
    screen: HelpScreen,
    *,
    base_url: str = "http://localhost:1234/v1",
    model: str = "saved-model",
    api_key: str = "",
    save_api_key: bool = False,
) -> None:
    screen.query_one("#ai-form-local-base-url", Input).value = base_url
    screen.query_one("#ai-form-local-model", Input).value = model
    screen.query_one("#ai-form-local-api-key", Input).value = api_key
    screen.query_one("#ai-form-save-api-key", Checkbox).value = save_api_key


def _status_text(screen: HelpScreen) -> str:
    return str(screen.query_one("#ai-form-status", Static).render())


def _log_lines(panel: AIChatPanel) -> list[str]:
    """🔵 Intent: AIChatPanel#ai-log の lines を string list で返す。"""
    log = panel.query_one("#ai-log", RichLog)
    out: list[str] = []
    for line in log.lines:
        if hasattr(line, "text"):
            out.append(line.text)
        else:
            out.append(str(line))
    return out


async def _wait_until_test_finished(
    pilot: Any,
    screen: HelpScreen,
    timeout: float = 5.0,
) -> None:
    """🔵 Intent: status が「テスト中」「テスト未実行」以外 (= 完了) まで待つ。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        await pilot.pause()
        text = _status_text(screen)
        if "テスト中" not in text and text != AI_FORM_STATUS_INITIAL:
            return
    raise AssertionError(
        f"connection test did not finish within {timeout}s "
        f"(status={_status_text(screen)!r})"
    )


async def _open_help_ai_tab(pilot: Any, app: TuiApp) -> HelpScreen:
    """🔵 Intent: ? キーで HelpScreen を開き、AI タブを選択する。"""
    await pilot.press("question_mark")
    await pilot.pause()
    screen = app.screen
    assert isinstance(screen, HelpScreen)
    tabs = screen.query_one("#help-tabs", TabbedContent)
    tabs.active = "help-tab-ai"
    await pilot.pause()
    return screen


# ---------------------------------------------------------------------------
# 1. 正常系フロー: 編集 → Test → Save → 動的 reload


async def test_ai_settings_save_and_reload_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD §5.4 / §10: ユーザーフロー全体が Pilot で完走する。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    # create_ai_agent をモック (TuiApp.replace_ai_agent 経由で呼ばれる経路)
    new_agent: AIAgent = FakeAgent(model="reborn-model")  # type: ignore[assignment]
    create_calls: list[tuple[tuple, dict]] = []

    def _spy_create(*args: Any, **kwargs: Any) -> AIAgent:
        create_calls.append((args, kwargs))
        return new_agent

    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _spy_create, raising=False
    )

    app = _make_app(tmp_path, ai_config=AIConfig(), agent=FakeAgent(model="initial"))

    async with app.run_test() as pilot:
        await pilot.pause()
        # 🔵 ? で HelpScreen を開く
        screen = await _open_help_ai_tab(pilot, app)

        # 🔵 Local Base URL 編集
        base_url_input = screen.query_one("#ai-form-local-base-url", Input)
        base_url_input.value = "http://reborn-host/v1"
        # model も編集 (新しい設定だと判別しやすくする)
        screen.query_one("#ai-form-local-model", Input).value = "reborn-model"
        await pilot.pause()

        # 🔵 Test ボタン押下 (urlopen=200 をモック)
        # ボタンは VerticalScroll 配下で画面外にあり pilot.click が
        # OutOfBounds を投げるため、内部ハンドラを直接呼んで Pilot 互換に保つ。
        with _patch_urlopen_ok():
            screen._on_test_pressed()
            await _wait_until_test_finished(pilot, screen)

        # 🔵 status="Test OK: local"、Save enabled
        assert "Test OK: local" in _status_text(screen)
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is False

        # 🔵 Save ボタン押下
        screen._on_save_pressed()
        await pilot.pause()

        # 🔵 config.yaml が tmp_path に書かれる
        assert cfg_path.exists()
        text = cfg_path.read_text(encoding="utf-8")
        assert "reborn-host" in text
        assert "reborn-model" in text

        # 🔵 TuiApp._agent が新インスタンスに差替
        assert app._agent is new_agent
        # 🔵 AIChatPanel._agent も更新
        panel = app.query_one(AIChatPanel)
        assert panel._agent is new_agent
        # 🔵 RichLog 末尾に "AI agent reloaded"
        lines = _log_lines(panel)
        assert any("AI agent reloaded" in line for line in lines)
        # 🔵 create_ai_agent は (self._ai_config, enabled=True) のみで呼ばれる
        # (CLI override は渡さない: PRD F5)
        assert len(create_calls) == 1
        args, kwargs = create_calls[0]
        # 第一引数は AIConfig (= self._ai_config) で渡される
        assert len(args) == 1
        assert isinstance(args[0], AIConfig)
        assert kwargs == {"enabled": True}

        # 🔵 ESC で HelpScreen を閉じてもチャット入力再開可能
        await pilot.press("escape")
        await pilot.pause()
        # 元 (default) Screen に戻り、AIChatPanel の Input が enabled
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is False


# ---------------------------------------------------------------------------
# 2. cloud 失敗フロー: create_ai_agent=None → Test 失敗 → Save disabled


async def test_cloud_test_failure_keeps_save_disabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD F4 受入基準: cloud で env キー無し → Save disabled、agent 差替なし。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    # cloud test worker 内の create_ai_agent を None にする
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.help_screen_test_worker.create_ai_agent",
        lambda *a, **kw: None,
    )

    # tui_app.create_ai_agent (replace_ai_agent から呼ばれる) は呼ばれないはず
    replace_calls: list[Any] = []
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent",
        lambda *a, **kw: replace_calls.append((a, kw)) or None,
        raising=False,
    )

    initial_agent = FakeAgent(model="initial")
    app = _make_app(
        tmp_path,
        ai_config=AIConfig(provider="cloud"),
        agent=initial_agent,  # type: ignore[arg-type]
    )

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)

        # cloud RadioButton を選択
        cloud_rb = screen.query_one("#ai-form-radio-cloud")
        cloud_rb.value = True  # type: ignore[attr-defined]
        await pilot.pause()
        # base_url / model はバリデーションを通せる値にしておく
        screen.query_one(
            "#ai-form-local-base-url", Input
        ).value = "http://localhost:1234/v1"
        screen.query_one("#ai-form-local-model", Input).value = "m-local"
        await pilot.pause()

        # 🔵 Test 押下 → cloud 経路で create_ai_agent が None → 失敗
        screen._on_test_pressed()
        await _wait_until_test_finished(pilot, screen)

        # 🔵 status: 失敗、Save disabled、_test_ok_for_values=None
        text = _status_text(screen)
        assert "Test failed" in text
        save_btn = screen.query_one("#ai-form-save", Button)
        assert save_btn.disabled is True
        assert screen._test_ok_for_values is None

        # 🔵 Save (disabled でもクリックは届く可能性あり) を防御的に押しても
        #   replace_ai_agent は走らない
        screen._on_save_pressed()
        await pilot.pause()

        # 🔵 config.yaml は書き出されない
        assert not cfg_path.exists()
        # 🔵 replace_ai_agent (= tui_app.create_ai_agent) も呼ばれない
        assert replace_calls == []
        # 🔵 _agent は元のまま
        assert app._agent is initial_agent


# ---------------------------------------------------------------------------
# 3. 未保存破棄: 編集 → ESC → 再 Open で前値が表示


async def test_unsaved_edits_discarded_on_escape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD F7: 編集中に ESC で閉じても config.yaml は変わらず、
    再 Open で初期値が表示される。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg_path = tmp_path / "aidd-fv" / "config.yaml"

    initial_ai = AIConfig(
        provider="local",
        local=AILocalConfig(
            base_url="http://initial-host/v1",
            model="initial-model",
            api_key="",
        ),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    app = _make_app(tmp_path, ai_config=initial_ai)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)

        # 編集
        screen.query_one("#ai-form-local-model", Input).value = "edited-but-not-saved"
        await pilot.pause()

        # ESC で閉じる
        await pilot.press("escape")
        await pilot.pause()

        # config.yaml は未作成
        assert not cfg_path.exists()

        # 再 Open: フォーム初期値は initial_ai のまま
        screen2 = await _open_help_ai_tab(pilot, app)
        assert screen2.query_one("#ai-form-local-model", Input).value == "initial-model"
        assert (
            screen2.query_one("#ai-form-local-base-url", Input).value
            == "http://initial-host/v1"
        )


# ---------------------------------------------------------------------------
# 4. CLI override 非反映: フォーム初期値は AppConfig.ai.provider


async def test_cli_override_does_not_affect_form_initial_provider(
    tmp_path: Path,
) -> None:
    """🔵 PRD F5: CLI で `--ai-provider cloud` 相当の override をしても、
    フォーム初期値の Provider は AppConfig.ai.provider (= local) を表示する。

    HelpScreen は app_config / ai_config (= AppConfig 経由の値) のみ参照し、
    CLI override 値 (provider_override) は伝搬しないことで担保される。
    """
    # ai_config は local だが、ランタイムは override で cloud を使っている想定
    ai_config = AIConfig(provider="local")
    app = _make_app(tmp_path, ai_config=ai_config)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)

        # フォームの Provider RadioSet は ai_config.provider="local" を選択
        local_rb = screen.query_one("#ai-form-radio-local")
        cloud_rb = screen.query_one("#ai-form-radio-cloud")
        assert local_rb.value is True  # type: ignore[attr-defined]
        assert cloud_rb.value is False  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# 5. agent 再生成では CLI override を渡さない


async def test_replace_ai_agent_does_not_pass_overrides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD F5: Save 後の create_ai_agent 呼出は (ai_config, enabled=True) のみ。
    base_url_override / model_override / provider_override は渡さない。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    new_agent: AIAgent = FakeAgent()  # type: ignore[assignment]
    create_calls: list[tuple[tuple, dict]] = []

    def _spy_create(*args: Any, **kwargs: Any) -> AIAgent:
        create_calls.append((args, kwargs))
        return new_agent

    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent", _spy_create, raising=False
    )

    app = _make_app(tmp_path, ai_config=AIConfig())

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key="",
            save_api_key=False,
        )
        await pilot.pause()
        with _patch_urlopen_ok():
            screen._on_test_pressed()
            await _wait_until_test_finished(pilot, screen)
        assert "Test OK: local" in _status_text(screen)
        screen._on_save_pressed()
        await pilot.pause()

    assert len(create_calls) == 1
    args, kwargs = create_calls[0]
    # ✅ override 系 kwargs は含まれない
    assert "provider_override" not in kwargs
    assert "base_url_override" not in kwargs
    assert "model_override" not in kwargs
    assert kwargs == {"enabled": True}
    # ✅ 第一引数は AIConfig (self._ai_config)
    assert len(args) == 1
    assert isinstance(args[0], AIConfig)


# ---------------------------------------------------------------------------
# 6. api_key マスキング (NFR-004)


async def test_api_key_not_leaked_to_status_or_log(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 NFR-004: 編集 → Test → Save の通しで生 api_key が status / RichLog
    に含まれないことを確認する。"""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    secret = "my-super-secret-key-xyz"

    # create_ai_agent をスタブ (Save 後に呼ばれる)
    new_agent: AIAgent = FakeAgent()  # type: ignore[assignment]
    monkeypatch.setattr(
        "aidd_fv.commands.tui_app.create_ai_agent",
        lambda *a, **kw: new_agent,
        raising=False,
    )

    app = _make_app(tmp_path, ai_config=AIConfig())

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)
        _set_form_values(
            screen,
            base_url="http://h/v1",
            model="m1",
            api_key=secret,
            save_api_key=True,
        )
        await pilot.pause()
        with _patch_urlopen_ok():
            screen._on_test_pressed()
            await _wait_until_test_finished(pilot, screen)
        # status に生 api_key を含まない
        status_after_test = _status_text(screen)
        assert secret not in status_after_test
        assert "Test OK" in status_after_test

        screen._on_save_pressed()
        await pilot.pause()
        status_after_save = _status_text(screen)
        # status (Saved to ...) に生 api_key を含まない
        assert secret not in status_after_save

        # AIChatPanel.RichLog にも生 api_key を含まない
        panel = app.query_one(AIChatPanel)
        for line in _log_lines(panel):
            assert secret not in line


# ---------------------------------------------------------------------------
# 既存テスト互換: HelpScreen 引数なし / AIChatPanel(agent=None)


async def test_helpscreen_no_args_still_works(tmp_path: Path) -> None:
    """🔵 NFR-005: HelpScreen() 引数なしで生成・表示できる。"""
    app = _make_app(tmp_path, ai_config=None)

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = HelpScreen()
        await app.push_screen(screen)
        await pilot.pause()
        # AI タブも表示できる
        tabs = screen.query_one("#help-tabs", TabbedContent)
        tabs.active = "help-tab-ai"
        await pilot.pause()
        # フォームの主要 widget が存在
        screen.query_one("#ai-form-local-base-url", Input)
        screen.query_one("#ai-form-test", Button)


async def test_ai_chat_panel_agent_none_still_disabled_mode(
    tmp_path: Path,
) -> None:
    """🔵 task 001 互換: AIChatPanel(agent=None) は disabled モードで起動する。"""
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = app.query_one(AIChatPanel)
        inp = panel.query_one("#ai-input", Input)
        assert inp.disabled is True
        # mount 時の AI disabled メッセージが出ている
        lines = _log_lines(panel)
        assert any("AI disabled" in line for line in lines)


# ---------------------------------------------------------------------------
# テスト間で _test_ok_for_values が tuple として astuple(values) と一致する保証


async def test_test_ok_for_values_matches_astuple(tmp_path: Path) -> None:
    """🔵 _mark_test_passed の代わりに実 Test 経路が astuple(values) を保存する。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _open_help_ai_tab(pilot, app)
        _set_form_values(screen, base_url="http://h/v1", model="m1")
        await pilot.pause()
        with _patch_urlopen_ok():
            screen._on_test_pressed()
            await _wait_until_test_finished(pilot, screen)
        assert screen._test_ok_for_values is not None
        assert screen._test_ok_for_values == astuple(screen._current_form_values())
