"""Tests for SearchController (auto-search-on-select task 007).

🔵 SearchController の debounce / 同一キーワードskip / 排他worker / cancel /
   enter/exit 切替えを検証する。SearchService は最小 mock、enter/exit は spy。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Static

from aidd_fv.commands.tui_search_state import SearchController
from aidd_fv.services.search_service import (
    SearchQuery,
    SearchResult,
)

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


# ---------------------------------------------------------------------------
# Helpers


class _MockSearchService:
    """🔵 SearchService.search() を観測 / 制御するための test double。

    - call_count: search が await された回数 (ただしキャンセル前の入場含む)
    - calls: 受け取った keyword リスト
    - hold: True の場合 search を _release.set() まで待たせる (cancel 観測用)
    - root: SearchQuery.root と一致させるための値
    """

    def __init__(self, root: Path) -> None:
        self._root: Path = root
        self.call_count: int = 0
        self.calls: list[str] = []
        self.hold: bool = False
        self._release: asyncio.Event = asyncio.Event()
        self.cancel_count: int = 0

    def release(self) -> None:
        self._release.set()

    async def search(self, query: SearchQuery) -> SearchResult:
        self.call_count += 1
        self.calls.append(query.keyword)
        if self.hold:
            try:
                await self._release.wait()
            except asyncio.CancelledError:
                self.cancel_count += 1
                raise
        return SearchResult(
            query=query,
            file_name_hits=(),
            grep_hits=(),
            file_name_truncated=False,
            grep_truncated=False,
            error=None,
        )


class _SpyController(SearchController):
    """🔵 enter/exit_search_mode を spy するサブクラス。"""

    def __init__(self, app: App, service: _MockSearchService, root: Path) -> None:
        super().__init__(app, service, root)  # type: ignore[arg-type]
        self.enter_calls: list[SearchResult] = []
        self.exit_calls: int = 0

    def enter_search_mode(self, result: SearchResult) -> None:
        super().enter_search_mode(result)
        self.enter_calls.append(result)

    def exit_search_mode(self) -> None:
        super().exit_search_mode()
        self.exit_calls += 1


class _Host(App[None]):
    """🔵 Pilot で SearchController を駆動するための最小 App。"""

    def __init__(self) -> None:
        super().__init__()
        self.controller: _SpyController | None = None

    def compose(self) -> ComposeResult:
        # 🔵 何か 1 個 mount しないと App が空で落ちる場合がある。
        yield Static("placeholder", id="placeholder")


# ---------------------------------------------------------------------------
# 純粋関数テスト: _normalize


def test_normalize_strips_and_validates_basic() -> None:
    assert SearchController._normalize("  foo  ") == "foo"
    assert SearchController._normalize("a") is None
    assert SearchController._normalize("") is None
    assert SearchController._normalize("a b") is None


def test_normalize_full_width_space_rejected() -> None:
    # 🔵 全角空白を含むキーワードは None
    assert SearchController._normalize("a　b") is None


def test_normalize_tab_and_newline_rejected() -> None:
    assert SearchController._normalize("a\tb") is None
    assert SearchController._normalize("a\nb") is None


def test_normalize_returns_unicode_keyword() -> None:
    # 🔵 strip 後 2 文字以上で空白なし → 通る
    assert SearchController._normalize("  日本語  ") == "日本語"


# ---------------------------------------------------------------------------
# debounce + worker 動作テスト


async def test_on_text_selected_triggers_search_after_debounce(
    tmp_path: Path,
) -> None:
    """🔵 250ms debounce 経過後に SearchService.search が 1 回呼ばれる。"""
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("hello")
        # 250ms 未経過: まだ search 起動していない
        await pilot.pause()
        assert service.call_count == 0
        # debounce 経過 (300ms) → worker 起動 → service.search 完了
        await pilot.pause(0.3)
        await pilot.pause()
        assert service.call_count == 1
        assert service.calls == ["hello"]
        # 完了後 enter_search_mode が呼ばれている
        assert len(controller.enter_calls) == 1
        assert controller._active is True


async def test_same_keyword_repeated_does_not_research(tmp_path: Path) -> None:
    """🔵 同一キーワード連続入力時、2 回目は skip (mock 呼出 1 回)。"""
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("foo")
        await pilot.pause(0.3)
        await pilot.pause()
        assert service.call_count == 1
        # 2 回目: 同一キーワード (大文字小文字違いも含めて skip)
        controller.on_text_selected("FOO")
        await pilot.pause(0.3)
        await pilot.pause()
        assert service.call_count == 1


async def test_debounce_resets_on_new_input(tmp_path: Path) -> None:
    """🔵 250ms 経過前の新規入力でタイマーがリセット。最終キーワードでのみ検索。"""
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("foo")
        # debounce 中に別キーワード
        await pilot.pause(0.05)
        controller.on_text_selected("bar")
        await pilot.pause(0.05)
        controller.on_text_selected("baz")
        # 全 debounce 経過待ち
        await pilot.pause(0.4)
        await pilot.pause()
        assert service.call_count == 1
        assert service.calls == ["baz"]


async def test_running_search_cancelled_by_new_input(tmp_path: Path) -> None:
    """🔵 検索中に新規 on_text_selected が来たら exclusive worker が cancel される。"""
    service = _MockSearchService(root=tmp_path)
    service.hold = True
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("first")
        # debounce 経過 → worker 起動 → service.search が hold で停止中
        await pilot.pause(0.3)
        await pilot.pause()
        assert service.call_count == 1
        # 検索中に新規入力 → 古い worker が exclusive で cancel される
        controller.on_text_selected("second")
        await pilot.pause(0.3)
        await pilot.pause(0.05)
        # release を解く前に cancel が起きている
        # 新しい worker は service.hold=True のため running
        assert service.call_count == 2
        assert service.cancel_count >= 1
        # 後始末: hold を解く
        service.hold = False
        service.release()
        await pilot.pause()


async def test_on_selection_cleared_cancels_and_exits(tmp_path: Path) -> None:
    """🔵 on_selection_cleared で進行中タスクcancel + exit_search_mode。"""
    service = _MockSearchService(root=tmp_path)
    service.hold = True
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("foo")
        await pilot.pause(0.3)
        await pilot.pause()
        assert service.call_count == 1
        # selection cleared
        controller.on_selection_cleared()
        await pilot.pause(0.05)
        assert service.cancel_count >= 1
        assert controller.exit_calls >= 1
        assert controller._active is False
        # cleanup
        service.hold = False
        service.release()
        await pilot.pause()


async def test_enter_search_mode_called_on_completion(tmp_path: Path) -> None:
    """🔵 検索完了で enter_search_mode(result) が呼ばれ、_active=True。"""
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("hello")
        await pilot.pause(0.3)
        await pilot.pause()
        assert len(controller.enter_calls) == 1
        result = controller.enter_calls[0]
        assert result.query.keyword == "hello"
        assert controller._active is True


async def test_re_entry_keeps_active_with_different_keyword(tmp_path: Path) -> None:
    """🔵 _active=True で別キーワード結果到達時、enter_search_mode は呼ばれ続ける。

    (009 で update のみ実装。本タスクでは _active が True を維持する事を確認。)
    """
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("first")
        await pilot.pause(0.3)
        await pilot.pause()
        assert controller._active is True
        # 別キーワード
        controller.on_text_selected("second")
        await pilot.pause(0.3)
        await pilot.pause()
        assert len(controller.enter_calls) == 2
        assert controller._active is True


async def test_enter_called_even_on_error_result(tmp_path: Path) -> None:
    """🔵 SearchService がエラー結果でも enter_search_mode が呼ばれる。"""

    class _ErrService(_MockSearchService):
        async def search(self, query: SearchQuery) -> SearchResult:
            self.call_count += 1
            self.calls.append(query.keyword)
            return SearchResult(
                query=query,
                file_name_hits=(),
                grep_hits=(),
                file_name_truncated=False,
                grep_truncated=False,
                error="ripgrep が見つかりません",
            )

    service = _ErrService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)  # type: ignore[arg-type]
        controller.on_text_selected("hello")
        await pilot.pause(0.3)
        await pilot.pause()
        assert len(controller.enter_calls) == 1
        assert controller.enter_calls[0].error is not None


async def test_short_keyword_does_not_trigger_search(tmp_path: Path) -> None:
    """🔵 短すぎる / 空白を含むキーワードは何もしない (debounce すら開始しない)。"""
    service = _MockSearchService(root=tmp_path)
    app = _Host()
    async with app.run_test() as pilot:
        controller = _SpyController(app, service, tmp_path)
        controller.on_text_selected("a")
        controller.on_text_selected("a b")
        controller.on_text_selected("")
        await pilot.pause(0.4)
        await pilot.pause()
        assert service.call_count == 0
        assert len(controller.enter_calls) == 0
