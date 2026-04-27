"""Tests for WorktreeSwitchConfirmDialog (TASK-007 / PRD FR-06).

dirty 時の確認ダイアログ ModalScreen のキー操作・ボタン操作・表示内容を検証する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.app import App, ComposeResult
from textual.widgets import Button

from aidd_fv.commands.widgets.worktree_switch_confirm import (
    WorktreeSwitchChoice,
    WorktreeSwitchConfirmDialog,
)


class _Host(App[None]):
    """🔵 ModalScreen をテストするための最小 App ホスト。"""

    def __init__(self, *, current_path: Path | None) -> None:
        super().__init__()
        self._current_path = current_path
        self.result: WorktreeSwitchChoice | None = None
        self._dismiss_called: bool = False

    def compose(self) -> ComposeResult:
        return iter(())

    async def on_mount(self) -> None:
        def _cb(value: WorktreeSwitchChoice | None) -> None:
            self._dismiss_called = True
            self.result = value

        await self.push_screen(
            WorktreeSwitchConfirmDialog(current_path=self._current_path),
            _cb,
        )


async def _wait_dismiss(pilot: Any, timeout: float = 2.0) -> None:
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if getattr(pilot.app, "_dismiss_called", False):
            return
        await pilot.pause(0.05)


async def test_dialog_displays_filename_and_message(tmp_path: Path) -> None:
    target = tmp_path / "hello.py"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, WorktreeSwitchConfirmDialog)
        # 全テキストを文字列化して連結
        from textual.widgets import Label

        texts = [str(lbl.content) for lbl in screen.query(Label)]
        joined = "\n".join(texts)
        assert "未保存の変更があります" in joined
        assert "hello.py" in joined


async def test_dialog_with_none_path_does_not_crash(tmp_path: Path) -> None:
    app = _Host(current_path=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, WorktreeSwitchConfirmDialog)
        from textual.widgets import Label

        texts = [str(lbl.content) for lbl in screen.query(Label)]
        joined = "\n".join(texts)
        assert "未保存の変更があります" in joined


async def test_d_key_dismisses_with_discard(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("d")
        await _wait_dismiss(pilot)
        assert app.result == "discard"


async def test_escape_key_dismisses_with_cancel(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("escape")
        await _wait_dismiss(pilot)
        assert app.result == "cancel"


async def test_s_key_dismisses_with_save(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("s")
        await _wait_dismiss(pilot)
        assert app.result == "save"


async def test_discard_button_click_dismisses_with_discard(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, WorktreeSwitchConfirmDialog)
        button = screen.query_one("#btn-discard", Button)
        button.press()
        await _wait_dismiss(pilot)
        assert app.result == "discard"


async def test_cancel_button_click_dismisses_with_cancel(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, WorktreeSwitchConfirmDialog)
        button = screen.query_one("#btn-cancel", Button)
        button.press()
        await _wait_dismiss(pilot)
        assert app.result == "cancel"


async def test_save_button_click_dismisses_with_save(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    app = _Host(current_path=target)
    async with app.run_test() as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, WorktreeSwitchConfirmDialog)
        button = screen.query_one("#btn-save", Button)
        button.press()
        await _wait_dismiss(pilot)
        assert app.result == "save"
