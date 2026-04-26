"""Tests for the AppHeader widget (right-pane-toggle / TASK-002)."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.widgets import Button

from aidd_fv.commands.widgets.app_header import AppHeader


class _Harness(App[None]):
    """Minimal app hosting only an AppHeader for unit-style tests."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed_events: list[Button.Pressed] = []

    def compose(self) -> ComposeResult:
        yield AppHeader()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.pressed_events.append(event)


async def test_app_header_mounts_with_toggle_button() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        buttons = pilot.app.query("#toggle-right")
        assert len(buttons) == 1
        assert isinstance(buttons.first(), Button)


async def test_toggle_button_initial_label_is_right_arrow() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        button = pilot.app.query_one("#toggle-right", Button)
        assert str(button.label) == "▶"


async def test_toggle_button_click_dispatches_pressed_event() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        await pilot.click("#toggle-right")
        await pilot.pause()
        assert len(app.pressed_events) >= 1
        assert app.pressed_events[-1].button.id == "toggle-right"
