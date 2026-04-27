"""🔵 task 006: 接続テスト worker (local/cloud + 30s timeout) のテスト群。

NFR-004: api_key 生値が status / log に出ないことを検証する。
"""

from __future__ import annotations

import socket
import time
import urllib.error
from dataclasses import astuple
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from textual.widgets import Button, Checkbox, Input, RadioSet, Static

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.help_screen import HelpScreen
from aidd_fv.commands.widgets.help_screen_ai_form import AIFormValues
from aidd_fv.services.ai_agent import AICallError
from aidd_fv.services.config import AICloudConfig, AIConfig, AILocalConfig


# ---------------------------------------------------------------------------
# Helpers (test_help_screen.py から最小流用)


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


def _make_app(tmp_path: Path) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )


async def _push_help_screen(
    app: TuiApp,
    pilot: Any,
    **kwargs: Any,
) -> HelpScreen:
    screen = HelpScreen(**kwargs)
    await app.push_screen(screen)
    await pilot.pause()
    return screen


def _set_form(
    screen: HelpScreen,
    *,
    provider: str = "local",
    base_url: str = "http://localhost:1234/v1",
    model: str = "test-model",
    api_key: str = "",
    save_api_key: bool = False,
) -> None:
    """🔵 Intent: フォーム値を直接設定してテスト前提を作る。"""
    radio = screen.query_one("#ai-form-provider", RadioSet)
    if provider == "cloud":
        rb = radio.query_one("#ai-form-radio-cloud")
    else:
        rb = radio.query_one("#ai-form-radio-local")
    rb.value = True  # type: ignore[attr-defined]
    screen.query_one("#ai-form-local-base-url", Input).value = base_url
    screen.query_one("#ai-form-local-model", Input).value = model
    screen.query_one("#ai-form-local-api-key", Input).value = api_key
    screen.query_one("#ai-form-save-api-key", Checkbox).value = save_api_key


def _status_text(screen: HelpScreen) -> str:
    return str(screen.query_one("#ai-form-status", Static).render())


async def _wait_until_status_changes(
    pilot: Any,
    screen: HelpScreen,
    initial_text: str,
    timeout: float = 5.0,
) -> None:
    """🔵 Intent: status 行のテキストが initial_text と異なる値に遷移するまで待つ。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        await pilot.pause()
        if _status_text(screen) != initial_text:
            return
    raise AssertionError(
        f"status did not change from {initial_text!r} within {timeout}s"
    )


async def _wait_until_test_finished(
    pilot: Any,
    screen: HelpScreen,
    timeout: float = 8.0,
) -> None:
    """🔵 Intent: status が "テスト中..." 以外 (= 完了) になるまで待つ。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        await pilot.pause()
        text = _status_text(screen)
        if "テスト中" not in text and text != "テスト未実行":
            return
    raise AssertionError(
        f"connection test did not finish within {timeout}s "
        f"(status={_status_text(screen)!r})"
    )


# ---------------------------------------------------------------------------
# バリデーション (urlopen / agent.chat 未呼出)


async def test_test_pressed_validation_empty_base_url(tmp_path: Path) -> None:
    """🔵 base_url 空 → status エラー、urlopen 未呼出。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, base_url="", model="m")
        await pilot.pause()
        with patch("urllib.request.urlopen") as mock_urlopen:
            screen._on_test_pressed()
            await pilot.pause()
            await pilot.pause()
            mock_urlopen.assert_not_called()
        text = _status_text(screen)
        assert "base_url is empty" in text
        assert screen.query_one("#ai-form-save", Button).disabled is True


async def test_test_pressed_validation_non_http_base_url(tmp_path: Path) -> None:
    """🔵 base_url が ftp:// → status エラー、urlopen 未呼出。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, base_url="ftp://x/", model="m")
        await pilot.pause()
        with patch("urllib.request.urlopen") as mock_urlopen:
            screen._on_test_pressed()
            await pilot.pause()
            await pilot.pause()
            mock_urlopen.assert_not_called()
        text = _status_text(screen)
        assert "must start with http" in text


async def test_test_pressed_validation_empty_model(tmp_path: Path) -> None:
    """🔵 local_model 空 → status エラー、urlopen 未呼出。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="")
        await pilot.pause()
        with patch("urllib.request.urlopen") as mock_urlopen:
            screen._on_test_pressed()
            await pilot.pause()
            await pilot.pause()
            mock_urlopen.assert_not_called()
        text = _status_text(screen)
        assert "model is empty" in text


# ---------------------------------------------------------------------------
# local 成功 / 失敗パス


async def test_local_test_success_enables_save(tmp_path: Path) -> None:
    """🔵 local 成功 (status=200) → "Test OK: local"、Save 有効、_test_ok 設定。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(
            screen,
            provider="local",
            base_url="http://localhost:1234/v1",
            model="m",
        )
        await pilot.pause()
        # urlopen を成功 (status=200) にモック
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = lambda self: self
        mock_resp.__exit__ = lambda self, *a: None
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            return_value=mock_resp,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test OK: local" in text
        assert screen.query_one("#ai-form-save", Button).disabled is False
        assert screen._test_ok_for_values is not None
        # values と一致
        expected = AIFormValues(
            provider="local",
            local_base_url="http://localhost:1234/v1",
            local_model="m",
            local_api_key="",
            save_api_key=False,
            cloud_model=AIConfig().cloud.model,
        )
        assert screen._test_ok_for_values == astuple(expected)


async def test_local_test_http_error(tmp_path: Path) -> None:
    """🔵 local HTTPError → "Test failed: HTTPError"、Save 無効。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m")
        await pilot.pause()
        err = urllib.error.HTTPError(
            url="http://localhost:1234/v1/models",
            code=404,
            msg="Not Found",
            hdrs=None,  # type: ignore[arg-type]
            fp=None,
        )
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            side_effect=err,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed" in text
        assert "HTTPError" in text
        assert screen.query_one("#ai-form-save", Button).disabled is True
        assert screen._test_ok_for_values is None


async def test_local_test_url_error(tmp_path: Path) -> None:
    """🔵 local URLError → "Test failed: URLError"。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m")
        await pilot.pause()
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed" in text
        assert "URLError" in text


async def test_local_test_socket_timeout(tmp_path: Path) -> None:
    """🔵 local socket.timeout → "Test failed: timeout"。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m")
        await pilot.pause()
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            side_effect=socket.timeout("timed out"),
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed: timeout" in text


async def test_local_test_non_200_status_fails(tmp_path: Path) -> None:
    """🔵 local 200 以外の status は失敗扱い。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m")
        await pilot.pause()
        mock_resp = MagicMock()
        mock_resp.status = 301
        mock_resp.__enter__ = lambda self: self
        mock_resp.__exit__ = lambda self, *a: None
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            return_value=mock_resp,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed" in text


@pytest.mark.parametrize(
    "base_url",
    ["http://localhost:1234/v1", "http://localhost:1234/v1/"],
)
async def test_local_test_base_url_trailing_slash(
    tmp_path: Path, base_url: str
) -> None:
    """🔵 base_url 末尾 / 有無に関わらず /models が 1 回だけ連結される。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, base_url=base_url, model="m")
        await pilot.pause()
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = lambda self: self
        mock_resp.__exit__ = lambda self, *a: None
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            return_value=mock_resp,
        ) as mock_urlopen:
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
            # urlopen に渡された Request の full_url を検証
            call_args = mock_urlopen.call_args
            req = call_args.args[0]
            url = req.full_url if hasattr(req, "full_url") else req.get_full_url()
            assert url == "http://localhost:1234/v1/models"


# ---------------------------------------------------------------------------
# cloud 成功 / 失敗パス


async def test_cloud_test_success(tmp_path: Path) -> None:
    """🔵 cloud agent.chat 成功 → "Test OK: cloud"、Save 有効。"""
    app = _make_app(tmp_path)
    ai_cfg = AIConfig(
        provider="cloud",
        local=AILocalConfig(base_url="http://localhost:1234/v1", model="m", api_key=""),
        cloud=AICloudConfig(model="anthropic/claude-sonnet-4"),
    )
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_cfg)
        _set_form(screen, provider="cloud", model="m")
        await pilot.pause()
        fake_agent = MagicMock()
        fake_agent.chat = MagicMock(return_value="pong")
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.create_ai_agent",
            return_value=fake_agent,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test OK: cloud" in text
        assert screen.query_one("#ai-form-save", Button).disabled is False


async def test_cloud_test_no_api_key(tmp_path: Path) -> None:
    """🔵 cloud で create_ai_agent が None → "Test failed: API key not set..."。"""
    app = _make_app(tmp_path)
    ai_cfg = AIConfig(provider="cloud")
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_cfg)
        _set_form(screen, provider="cloud", model="m")
        await pilot.pause()
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.create_ai_agent",
            return_value=None,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed" in text
        assert "API key not set or hermes unavailable" in text


async def test_cloud_test_chat_raises(tmp_path: Path) -> None:
    """🔵 cloud で agent.chat が AICallError → "Test failed"。"""
    app = _make_app(tmp_path)
    ai_cfg = AIConfig(provider="cloud")
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_cfg)
        _set_form(screen, provider="cloud", model="m")
        await pilot.pause()
        fake_agent = MagicMock()
        fake_agent.chat = MagicMock(side_effect=AICallError("upstream 500"))
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.create_ai_agent",
            return_value=fake_agent,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        assert "Test failed" in text
        assert screen.query_one("#ai-form-save", Button).disabled is True


async def test_cloud_test_timeout(tmp_path: Path) -> None:
    """🔵 cloud で agent.chat が 30s 以上ブロック → "Test failed: timeout"。

    実時間 30s 待たずに Future.result(timeout=...) のガードを検証するため、
    実装側のタイムアウト定数を一時的に短縮する。
    """
    app = _make_app(tmp_path)
    ai_cfg = AIConfig(provider="cloud")

    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=ai_cfg)
        _set_form(screen, provider="cloud", model="m")
        await pilot.pause()

        # chat が長時間ブロック (テスト時短縮で 2s 想定)
        def slow_chat(*a: Any, **kw: Any) -> str:
            time.sleep(10.0)
            return "pong"

        fake_agent = MagicMock()
        fake_agent.chat = slow_chat
        # タイムアウト定数を短縮
        with (
            patch(
                "aidd_fv.commands.widgets.help_screen_test_worker.CONNECTION_TIMEOUT_SECONDS",
                1.0,
            ),
            patch(
                "aidd_fv.commands.widgets.help_screen_test_worker.create_ai_agent",
                return_value=fake_agent,
            ),
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen, timeout=10.0)
        text = _status_text(screen)
        assert "Test failed: timeout" in text


# ---------------------------------------------------------------------------
# api_key マスキング (NFR-004)


async def test_api_key_not_leaked_to_status(tmp_path: Path) -> None:
    """🔵 NFR-004: 例外メッセージに api_key 生値が含まれていても status に出ない。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m", api_key="secret-key-xyz")
        await pilot.pause()
        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            side_effect=urllib.error.URLError("auth failed: secret-key-xyz"),
        ):
            screen._on_test_pressed()
            await pilot.pause()
            await _wait_until_test_finished(pilot, screen)
        text = _status_text(screen)
        # status から生キーが排除されていること (NFR-004)
        assert "secret-key-xyz" not in text
        # 一般的な失敗文言が出ていること
        assert "Test failed" in text


# ---------------------------------------------------------------------------
# ボタン disabled 制御


async def test_buttons_disabled_during_test_then_reenabled(tmp_path: Path) -> None:
    """🔵 テスト中: 全ボタン disabled。終了後 Test/Reset 復帰、Save は成功時のみ。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = await _push_help_screen(app, pilot, agent=None, ai_config=None)
        _set_form(screen, model="m")
        await pilot.pause()
        initial = _status_text(screen)

        # urlopen が遅延するようにし、テスト中の disabled 状態を観測する
        block_event = [True]

        def slow_urlopen(*a: Any, **kw: Any) -> Any:
            while block_event[0]:
                time.sleep(0.05)
            mock_resp = MagicMock()
            mock_resp.status = 200
            mock_resp.__enter__ = lambda self: mock_resp
            mock_resp.__exit__ = lambda self, *a: None
            return mock_resp

        with patch(
            "aidd_fv.commands.widgets.help_screen_test_worker.urllib.request.urlopen",
            side_effect=slow_urlopen,
        ):
            screen._on_test_pressed()
            await pilot.pause()
            # status が「テスト中」へ更新されるまで待つ
            await _wait_until_status_changes(pilot, screen, initial, timeout=2.0)
            # disabled 状態の検証
            test_btn = screen.query_one("#ai-form-test", Button)
            save_btn = screen.query_one("#ai-form-save", Button)
            reset_btn = screen.query_one("#ai-form-reset", Button)
            assert test_btn.disabled is True
            assert save_btn.disabled is True
            assert reset_btn.disabled is True
            # urlopen を解放
            block_event[0] = False
            # 完了文言まで待つ
            await _wait_until_status_changes(
                pilot, screen, _status_text(screen), timeout=4.0
            )
        # 終了後: Test/Reset 復帰、Save は成功時のみ enable
        text = _status_text(screen)
        test_btn = screen.query_one("#ai-form-test", Button)
        save_btn = screen.query_one("#ai-form-save", Button)
        reset_btn = screen.query_one("#ai-form-reset", Button)
        assert test_btn.disabled is False
        assert reset_btn.disabled is False
        if "Test OK" in text:
            assert save_btn.disabled is False
        else:
            assert save_btn.disabled is True
