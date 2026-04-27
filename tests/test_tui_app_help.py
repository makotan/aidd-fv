"""Tests for TuiApp ai_config / config_path wiring to HelpScreen.

🔵 ai-local-llm task 008: TuiApp.__init__ に ai_config / config_path を追加し、
action_show_help から HelpScreen に伝搬することを検証する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.help_screen import HelpScreen
from aidd_fv.services.config import AIConfig

pytestmark = pytest.mark.xdist_group("textual_tui_app_g")


# ---------------------------------------------------------------------------
# Fakes (test_help_screen.py から最小流用)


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


def _make_app(
    tmp_path: Path,
    *,
    ai_config: AIConfig | None = None,
    config_path: Path | None = None,
) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
        ai_config=ai_config,
        config_path=config_path,
    )


# ---------------------------------------------------------------------------
# 既存テスト互換: ai_config / config_path 省略でも生成できる


def test_tui_app_can_be_constructed_without_ai_config(tmp_path: Path) -> None:
    """🔵 既存呼び出しと互換: ai_config/config_path 省略可能。"""
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
    )
    assert app._ai_config is None
    assert app._config_path is None


def test_tui_app_accepts_ai_config_and_config_path(tmp_path: Path) -> None:
    """🔵 ai_config / config_path がキーワード引数で受け取れて保持される。"""
    cfg = AIConfig()
    cpath = tmp_path / "config.yaml"
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=FakeFileIO(),
        git=FakeGitInfo(),
        ai_config=cfg,
        config_path=cpath,
    )
    assert app._ai_config is cfg
    assert app._config_path == cpath


# ---------------------------------------------------------------------------
# action_show_help 経由で HelpScreen に伝搬する


async def test_action_show_help_propagates_ai_config_to_helpscreen(
    tmp_path: Path,
) -> None:
    """🔵 ? キー -> HelpScreen が agent / ai_config / config_path を保持する。"""
    cfg = AIConfig()
    cpath = tmp_path / "config.yaml"
    app = _make_app(tmp_path, ai_config=cfg, config_path=cpath)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        # 🔵 HelpScreen 側の保持属性で確認 (タスク006 で追加済み)
        assert screen._agent is None
        assert screen._ai_config is cfg
        assert screen._config_path == cpath


async def test_action_show_help_without_ai_config_passes_none(
    tmp_path: Path,
) -> None:
    """🔵 ai_config 未指定でも HelpScreen は None を受け取って表示できる。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        assert screen._ai_config is None
        assert screen._config_path is None


# ---------------------------------------------------------------------------
# task 003: action_show_help が app_config=self._loaded_cfg を伝搬する


async def test_action_show_help_propagates_app_config_to_helpscreen(
    tmp_path: Path,
) -> None:
    """🔵 task 003: ? -> HelpScreen が TuiApp._loaded_cfg を受け取る。"""
    app = _make_app(tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        # on_mount で _loaded_cfg が AppConfig として設定されている
        loaded = app._loaded_cfg
        assert loaded is not None
        await pilot.press("question_mark")
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, HelpScreen)
        # 🔵 task 003: app_config が同一参照で伝搬される
        assert screen._app_config is loaded
