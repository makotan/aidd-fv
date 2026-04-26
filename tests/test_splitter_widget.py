"""Tests for the Splitter widget (TASK-004 / pane-size-config)."""

from __future__ import annotations

import unittest.mock

from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Static

from agent_tsumiki.commands.widgets.splitter import Splitter


class _Harness(App[None]):
    """Minimal app hosting a target Static + Splitter for unit-style tests."""

    def __init__(
        self,
        *,
        sign: int = 1,
        min_width: int = 10,
        max_width: int = 50,
    ) -> None:
        super().__init__()
        self._sign = sign
        self._min_width = min_width
        self._max_width = max_width
        self.resized_messages: list[Splitter.Resized] = []

    def compose(self) -> ComposeResult:
        with Horizontal():
            target = Static("target", id="dummy")
            target.styles.width = 20
            yield target
            yield Splitter(
                "dummy",
                min_width=self._min_width,
                max_width_fn=lambda: self._max_width,
                sign=self._sign,
                id="sp",
            )

    def on_splitter_resized(self, message: Splitter.Resized) -> None:
        self.resized_messages.append(message)


def _fake_event(screen_x: int) -> unittest.mock.MagicMock:
    fake = unittest.mock.MagicMock()
    fake.screen_x = screen_x
    return fake


async def test_splitter_mounts_with_width_one() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        assert splitter.size.width == 1


async def test_on_mouse_move_without_drag_is_noop() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        before_w = target.styles.width
        splitter.on_mouse_move(_fake_event(screen_x=999))
        await pilot.pause()
        assert target.styles.width == before_w
        assert app.resized_messages == []


async def test_on_mouse_move_updates_target_width_positive_sign() -> None:
    app = _Harness(sign=1, min_width=5, max_width=100)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        # Manually simulate post-mouse-down state.
        splitter._drag_origin_x = 5
        splitter._target_start_w = 20
        splitter.on_mouse_move(_fake_event(screen_x=15))
        await pilot.pause()
        # 20 + (15 - 5) * +1 = 30
        assert int(target.styles.width.value) == 30
        assert len(app.resized_messages) == 1
        assert app.resized_messages[0].target_id == "dummy"
        assert app.resized_messages[0].new_width == 30


async def test_on_mouse_move_clamps_to_min_width() -> None:
    app = _Harness(sign=1, min_width=15, max_width=40)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin_x = 30
        splitter._target_start_w = 30
        # delta = 0 - 30 = -30 -> 30 + (-30) = 0, clamped to 15.
        splitter.on_mouse_move(_fake_event(screen_x=0))
        await pilot.pause()
        assert int(target.styles.width.value) == 15
        assert app.resized_messages[-1].new_width == 15


async def test_on_mouse_move_clamps_to_max_width() -> None:
    app = _Harness(sign=1, min_width=5, max_width=40)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin_x = 0
        splitter._target_start_w = 30
        # delta = 100, new_w = 130, clamped to 40.
        splitter.on_mouse_move(_fake_event(screen_x=100))
        await pilot.pause()
        assert int(target.styles.width.value) == 40
        assert app.resized_messages[-1].new_width == 40


async def test_on_mouse_move_negative_sign_shrinks_target() -> None:
    app = _Harness(sign=-1, min_width=5, max_width=100)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin_x = 0
        splitter._target_start_w = 30
        # delta = +10, sign=-1 -> 30 + 10 * -1 = 20.
        splitter.on_mouse_move(_fake_event(screen_x=10))
        await pilot.pause()
        assert int(target.styles.width.value) == 20
        assert app.resized_messages[-1].new_width == 20


async def test_on_mouse_down_records_state() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        # capture_mouse may raise outside of real event dispatch; patch it.
        with unittest.mock.patch.object(splitter, "capture_mouse"):
            splitter.on_mouse_down(_fake_event(screen_x=42))
        assert splitter._drag_origin_x == 42
        assert splitter._target_start_w == target.size.width


async def test_on_mouse_up_resets_state_and_releases() -> None:
    app = _Harness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        splitter._drag_origin_x = 100
        splitter._target_start_w = 25
        with unittest.mock.patch.object(splitter, "release_mouse") as released:
            splitter.on_mouse_up(_fake_event(screen_x=120))
            released.assert_called_once()
        assert splitter._drag_origin_x is None


async def test_resized_message_fields() -> None:
    msg = Splitter.Resized("foo", 42)
    assert msg.target_id == "foo"
    assert msg.new_width == 42
