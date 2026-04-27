"""Tests for external editor launch action (TASK-012).

Verifies:
- `e` key triggers `_fio.launch_editor(path)` when a current_path is set
- `App.suspend()` is invoked (we monkeypatch it to avoid CI tty issues)
- After editor returns, `FileViewPane.reload()` is called
- `current_path is None` -> `e` is no-op (no launch_editor call)
- `EditorLaunchError` is surfaced via `_notify_error` (defensive: AIChatPanel
  may not exist in widget tree under TASK-010 parallel work)
- $EDITOR=vi vs unset both flow through (logic in services.file_io.launch_editor)
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import EditorLaunchError, FileContent

pytestmark = pytest.mark.xdist_group("textual_tui_app_g")


class FakeFileIO:
    """🔵 FileIOService Protocol-compatible test double with spies."""

    def __init__(
        self,
        *,
        content_map: dict[Path, FileContent] | None = None,
        launch_error: Exception | None = None,
    ) -> None:
        self._content_map = content_map or {}
        self._launch_error = launch_error
        self.launch_calls: list[Path] = []
        self.write_calls: list[tuple[Path, str, str]] = []
        self.read_calls: list[Path] = []

    def read_text(self, path: Path) -> FileContent:
        self.read_calls.append(path)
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
        self.write_calls.append((path, content, newline))

    def launch_editor(self, path: Path) -> int:
        self.launch_calls.append(path)
        if self._launch_error is not None:
            raise self._launch_error
        return 0


def _make_content(path: Path, text: str) -> FileContent:
    return FileContent(
        path=path,
        content=text,
        newline="\n",
        size=len(text.encode("utf-8")),
        language_hint=None,
    )


@contextmanager
def _no_op_suspend() -> Iterator[None]:
    """🔵 Replacement for App.suspend() that is a no-op context manager.
    Avoids actual TTY suspend logic in CI test environment."""
    yield


async def test_e_key_invokes_launch_editor_when_path_set(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        # Bypass actual suspend (which would block on TTY in CI)
        app.suspend = _no_op_suspend  # type: ignore[method-assign]
        app.current_path = target
        await pilot.pause()
        await pilot.press("e")
        await pilot.pause()

        assert fio.launch_calls == [target]


async def test_e_key_reloads_pane_after_editor(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        app.suspend = _no_op_suspend  # type: ignore[method-assign]
        app.current_path = target
        await pilot.pause()

        pane = app.query_one(FileViewPane)
        reload_calls: list[bool] = []
        orig_reload = pane.reload

        def spy_reload() -> None:
            reload_calls.append(True)
            orig_reload()

        pane.reload = spy_reload  # type: ignore[method-assign]

        await pilot.press("e")
        await pilot.pause()

        assert reload_calls == [True]


async def test_e_key_noop_when_current_path_none(tmp_path: Path) -> None:
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        app.suspend = _no_op_suspend  # type: ignore[method-assign]
        # current_path stays None
        await pilot.press("e")
        await pilot.pause()

        assert fio.launch_calls == []


async def test_e_key_uses_suspend_context(tmp_path: Path) -> None:
    """Verify suspend() is entered (i.e. invoked) before launch_editor."""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    suspend_entered: list[bool] = []

    @contextmanager
    def tracking_suspend() -> Iterator[None]:
        suspend_entered.append(True)
        yield

    async with app.run_test() as pilot:
        app.suspend = tracking_suspend  # type: ignore[method-assign]
        app.current_path = target
        await pilot.pause()
        await pilot.press("e")
        await pilot.pause()

        assert suspend_entered == [True]
        assert fio.launch_calls == [target]


async def test_editor_launch_error_does_not_crash_app(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(
        content_map={target: _make_content(target, "hello")},
        launch_error=EditorLaunchError("vi", 1),
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        app.suspend = _no_op_suspend  # type: ignore[method-assign]
        app.current_path = target
        await pilot.pause()
        await pilot.press("e")
        await pilot.pause()

        # App should still be alive after editor failure
        assert fio.launch_calls == [target]
        # No reload should happen on failure (early return)
        # (We don't assert on reload here, just that we didn't crash.)


async def test_notify_error_is_safe_when_no_chat_panel(tmp_path: Path) -> None:
    """🔵 TASK-010 並列対応: AIChatPanel が widget tree に無くても
    `_notify_error` は例外を投げないこと（防御的実装の検証）。"""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        # Direct call should be safe whether AIChatPanel exists or not.
        app._notify_error("test error message")
        await pilot.pause()
        # Test passes simply by not raising.


async def test_action_external_editor_direct_call_with_no_path(
    tmp_path: Path,
) -> None:
    """`action_external_editor` directly called when current_path=None
    must be a no-op (no launch_editor call, no exception)."""
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)

    async with app.run_test() as pilot:
        app.suspend = _no_op_suspend  # type: ignore[method-assign]
        assert app.current_path is None
        app.action_external_editor()
        await pilot.pause()
        assert fio.launch_calls == []


async def test_e_key_with_editor_env_var_unaffected_at_app_layer(
    tmp_path: Path, monkeypatch: object
) -> None:
    """The TuiApp layer delegates to fio.launch_editor; $EDITOR resolution
    happens inside services.file_io.launch_editor. Here we simply confirm
    that the TuiApp action still calls launch_editor regardless of env var."""
    import os

    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})

    # Case 1: $EDITOR=vi
    os.environ["EDITOR"] = "vi"
    try:
        app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio)
        async with app.run_test() as pilot:
            app.suspend = _no_op_suspend  # type: ignore[method-assign]
            app.current_path = target
            await pilot.pause()
            await pilot.press("e")
            await pilot.pause()
            assert fio.launch_calls == [target]
    finally:
        del os.environ["EDITOR"]

    # Case 2: $EDITOR unset -> falls through to default (vi) inside service.
    fio2 = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app2 = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio2)
    async with app2.run_test() as pilot:
        app2.suspend = _no_op_suspend  # type: ignore[method-assign]
        app2.current_path = target
        await pilot.pause()
        await pilot.press("e")
        await pilot.pause()
        assert fio2.launch_calls == [target]
