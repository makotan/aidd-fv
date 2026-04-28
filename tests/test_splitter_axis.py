"""Tests for the Splitter widget Y-axis support (TASK-001 axis-y)."""

from __future__ import annotations

import unittest.mock

import pytest
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

from aidd_fv.commands.widgets.splitter import Splitter

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


class _YHarness(App[None]):
    """🔵 Intent: Y 軸 Splitter のテスト用ホスト App。"""

    def __init__(
        self,
        *,
        sign: int = 1,
        min_width: int = 5,
        max_width: int = 50,
    ) -> None:
        super().__init__()
        self._sign = sign
        self._min_width = min_width
        self._max_width = max_width
        self.resized_messages: list[Splitter.Resized] = []

    def compose(self) -> ComposeResult:
        with Vertical():
            target = Static("target", id="dummy")
            target.styles.height = 20
            yield target
            yield Splitter(
                "dummy",
                min_width=self._min_width,
                max_width_fn=lambda: self._max_width,
                sign=self._sign,
                axis="y",
                id="sp",
            )

    def on_splitter_resized(self, message: Splitter.Resized) -> None:
        self.resized_messages.append(message)


def _fake_event_y(screen_y: int, screen_x: int = 0) -> unittest.mock.MagicMock:
    fake = unittest.mock.MagicMock()
    fake.screen_y = screen_y
    fake.screen_x = screen_x
    return fake


async def test_axis_y_default_css_switches() -> None:
    """🔵 axis="y" 指定時に DEFAULT_CSS_Y が適用され、width:1fr / height:1 になる。"""
    app = _YHarness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        # height は 1 セル固定
        assert splitter.size.height == 1


async def test_axis_x_default_css_unchanged() -> None:
    """🔵 axis 未指定 (x) は既存通り width:1 / height:1fr のまま。"""

    class _XHarness(App[None]):
        def compose(self) -> ComposeResult:
            target = Static("t", id="t")
            target.styles.width = 20
            yield target
            yield Splitter(
                "t",
                min_width=5,
                max_width_fn=lambda: 100,
                id="sp",
            )

    app = _XHarness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        assert splitter.size.width == 1


async def test_axis_y_on_mouse_move_updates_height_positive() -> None:
    """🔵 axis="y" + sign=+1 で screen_y 差分が target.styles.height に反映。"""
    app = _YHarness(sign=1, min_width=5, max_width=100)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin = 5
        splitter._target_start = 20
        splitter.on_mouse_move(_fake_event_y(screen_y=15))
        await pilot.pause()
        # 20 + (15 - 5) * +1 = 30
        assert int(target.styles.height.value) == 30
        assert len(app.resized_messages) == 1
        assert app.resized_messages[0].target_id == "dummy"
        assert app.resized_messages[0].new_width == 30


async def test_axis_y_on_mouse_move_clamps_to_min() -> None:
    """🔵 axis="y" で min_width を最低高さとして clamp する。"""
    app = _YHarness(sign=1, min_width=15, max_width=40)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin = 30
        splitter._target_start = 30
        # delta = 0 - 30 = -30 -> clamped to 15
        splitter.on_mouse_move(_fake_event_y(screen_y=0))
        await pilot.pause()
        assert int(target.styles.height.value) == 15
        assert app.resized_messages[-1].new_width == 15


async def test_axis_y_on_mouse_move_clamps_to_max() -> None:
    """🔵 axis="y" で max_width_fn を最大高さとして clamp する。"""
    app = _YHarness(sign=1, min_width=5, max_width=40)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin = 0
        splitter._target_start = 30
        # delta = 100, new = 130 -> clamped to 40
        splitter.on_mouse_move(_fake_event_y(screen_y=100))
        await pilot.pause()
        assert int(target.styles.height.value) == 40
        assert app.resized_messages[-1].new_width == 40


async def test_axis_y_on_mouse_move_negative_sign() -> None:
    """🔵 axis="y" + sign=-1 で逆方向に動作する。"""
    app = _YHarness(sign=-1, min_width=5, max_width=100)
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        splitter._drag_origin = 0
        splitter._target_start = 30
        # delta = +10, sign=-1 -> 30 + 10*-1 = 20
        splitter.on_mouse_move(_fake_event_y(screen_y=10))
        await pilot.pause()
        assert int(target.styles.height.value) == 20
        assert app.resized_messages[-1].new_width == 20


async def test_axis_y_on_mouse_move_without_drag_is_noop() -> None:
    """🔵 ドラッグ未開始 (mouse_down 前) の mouse_move は no-op。"""
    app = _YHarness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        before_h = target.styles.height
        splitter.on_mouse_move(_fake_event_y(screen_y=999))
        await pilot.pause()
        assert target.styles.height == before_h
        assert app.resized_messages == []


async def test_axis_y_on_mouse_down_records_y_state() -> None:
    """🔵 axis="y" の mouse_down が screen_y と target.size.height を退避する。"""
    app = _YHarness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#dummy", Static)
        with unittest.mock.patch.object(splitter, "capture_mouse"):
            splitter.on_mouse_down(_fake_event_y(screen_y=42, screen_x=999))
        assert splitter._drag_origin == 42
        assert splitter._target_start == target.size.height


async def test_axis_x_default_argument_keeps_x_behaviour() -> None:
    """🔵 axis を渡さないデフォルト呼び出しは X 軸動作 (width 更新) を維持。"""

    class _XHarness(App[None]):
        def __init__(self) -> None:
            super().__init__()
            self.resized_messages: list[Splitter.Resized] = []

        def compose(self) -> ComposeResult:
            target = Static("t", id="t")
            target.styles.width = 20
            yield target
            yield Splitter(
                "t",
                min_width=5,
                max_width_fn=lambda: 100,
                id="sp",
            )

        def on_splitter_resized(self, message: Splitter.Resized) -> None:
            self.resized_messages.append(message)

    app = _XHarness()
    async with app.run_test() as pilot:
        splitter = pilot.app.query_one("#sp", Splitter)
        target = pilot.app.query_one("#t", Static)
        splitter._drag_origin = 5
        splitter._target_start = 20
        fake = unittest.mock.MagicMock()
        fake.screen_x = 15
        fake.screen_y = 0
        splitter.on_mouse_move(fake)
        await pilot.pause()
        # 20 + (15 - 5) * +1 = 30, width が更新されること
        assert int(target.styles.width.value) == 30
        assert app.resized_messages[-1].new_width == 30
