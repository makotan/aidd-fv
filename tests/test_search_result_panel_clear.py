"""Tests for SearchResultPanel.clear() (Plan tui-full-reload Task 001).

🔵 PRD §5.3 で指示された clear() メソッドの副作用を検証する。
Ctrl+R 全体リロードから呼ばれ、検索結果パネルを初期表示状態に戻す。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rich.text import Text
from textual.app import App, ComposeResult
from textual.widgets import OptionList, Static

from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from aidd_fv.services.search_service import (
    FileNameHit,
    GrepHit,
    SearchQuery,
    SearchResult,
)

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


class _Host(App[None]):
    """🔵 SearchResultPanel を mount する単体テスト用 App。"""

    def __init__(self, *, root: Path) -> None:
        super().__init__()
        self._root = root

    def compose(self) -> ComposeResult:
        yield SearchResultPanel(root=self._root)


def _static_text(static: Static) -> str:
    r = getattr(static, "_Static__content", None)
    if isinstance(r, Text):
        return r.plain
    return str(r)


def _make_query(root: Path, keyword: str = "foo") -> SearchQuery:
    return SearchQuery(keyword=keyword, root=root)


def _make_normal_result(root: Path) -> SearchResult:
    query = _make_query(root)
    file_hits = (
        FileNameHit(path=Path("a.py")),
        FileNameHit(path=Path("sub/b.py")),
    )
    grep_hits = (
        GrepHit(
            path=Path("a.py"),
            line=10,
            before=("ctx1",),
            matched="hit line",
            after=("after1",),
        ),
    )
    return SearchResult(
        query=query,
        file_name_hits=file_hits,
        grep_hits=grep_hits,
        file_name_truncated=False,
        grep_truncated=False,
    )


# ---------------------------------------------------------------------------
# 基本副作用


async def test_clear_empties_hits_dicts(tmp_path: Path) -> None:
    """🔵 clear() 後、_file_hits_by_idx と _grep_hits_by_idx が空 dict。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(_make_normal_result(tmp_path))
        await pilot.pause()
        assert len(panel._file_hits_by_idx) > 0
        assert len(panel._grep_hits_by_idx) > 0

        panel.clear()
        await pilot.pause()

        assert panel._file_hits_by_idx == {}
        assert panel._grep_hits_by_idx == {}


async def test_clear_empties_option_lists(tmp_path: Path) -> None:
    """🔵 clear() 後、#files / #matches OptionList が option_count == 0。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(_make_normal_result(tmp_path))
        await pilot.pause()
        assert panel.query_one("#files", OptionList).option_count > 0
        assert panel.query_one("#matches", OptionList).option_count > 0

        panel.clear()
        await pilot.pause()

        assert panel.query_one("#files", OptionList).option_count == 0
        assert panel.query_one("#matches", OptionList).option_count == 0


async def test_clear_empties_keyword_header(tmp_path: Path) -> None:
    """🔵 clear() 後、#keyword-header が空文字。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(_make_normal_result(tmp_path))
        await pilot.pause()
        assert _static_text(panel.query_one("#keyword-header", Static)) != ""

        panel.clear()
        await pilot.pause()

        assert _static_text(panel.query_one("#keyword-header", Static)) == ""


# ---------------------------------------------------------------------------
# エラー状態からのクリア


async def test_clear_hides_error_block(tmp_path: Path) -> None:
    """🔵 エラー表示中に clear() を呼ぶと、エラー領域が非表示になる。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        # rg 未導入相当のエラー状態にする
        err_result = SearchResult(
            query=_make_query(tmp_path),
            file_name_hits=(),
            grep_hits=(),
            file_name_truncated=False,
            grep_truncated=False,
            error="ripgrep not found",
        )
        panel.update(err_result)
        await pilot.pause()
        assert panel.query_one("#error-message", Static).display is True

        panel.clear()
        await pilot.pause()

        assert panel.query_one("#error-message", Static).display is False
        assert panel.query_one("#install-macos", Static).display is False
        assert panel.query_one("#install-linux", Static).display is False
        assert panel.query_one("#install-windows", Static).display is False
        # 結果セクションも非表示 (初期表示状態へ)
        assert panel.query_one("#files-header", Static).display is False
        assert panel.query_one("#matches-header", Static).display is False
        assert panel.query_one("#files", OptionList).display is False
        assert panel.query_one("#matches", OptionList).display is False


# ---------------------------------------------------------------------------
# clear → update 再描画


async def test_clear_then_update_renders_result(tmp_path: Path) -> None:
    """🔵 clear() 後に update() を呼ぶと例外なく再描画される。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(_make_normal_result(tmp_path))
        await pilot.pause()

        panel.clear()
        await pilot.pause()

        # clear 後でも update が動く
        new_result = SearchResult(
            query=_make_query(tmp_path, keyword="bar"),
            file_name_hits=(FileNameHit(path=Path("z.py")),),
            grep_hits=(),
            file_name_truncated=False,
            grep_truncated=False,
        )
        panel.update(new_result)
        await pilot.pause()

        files_list = panel.query_one("#files", OptionList)
        assert files_list.option_count == 1
        keyword_header = panel.query_one("#keyword-header", Static)
        assert "bar" in _static_text(keyword_header)
        # 結果セクションが再表示されている
        assert panel.query_one("#files-header", Static).display is True
        assert files_list.display is True


# ---------------------------------------------------------------------------
# 冪等性


async def test_clear_is_idempotent_on_empty_state(tmp_path: Path) -> None:
    """🔵 既に空の状態で clear() を呼んでも例外が発生しない (冪等性)。"""
    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        await pilot.pause()

        # 何もしてない初期状態で 2 連続 clear()
        panel.clear()
        await pilot.pause()
        panel.clear()
        await pilot.pause()

        assert panel._file_hits_by_idx == {}
        assert panel._grep_hits_by_idx == {}
        assert panel.query_one("#files", OptionList).option_count == 0
        assert panel.query_one("#matches", OptionList).option_count == 0
        assert _static_text(panel.query_one("#keyword-header", Static)) == ""
