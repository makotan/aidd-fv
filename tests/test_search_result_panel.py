"""Tests for SearchResultPanel widget (auto-search-on-select task 008).

🔵 SearchResultPanel(Vertical) の構築・update・Jump メッセージ post を検証。
最小 App を組み、Pilot で widget を mount する。
"""

from __future__ import annotations

import pytest
from pathlib import Path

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


def _label(opt) -> str:  # noqa: ANN001
    prompt = opt.prompt
    if isinstance(prompt, Text):
        return prompt.plain
    return str(prompt)


def _static_text(static: Static) -> str:
    r = getattr(static, "_Static__content", None)
    if isinstance(r, Text):
        return r.plain
    return str(r)


def _make_query(root: Path, keyword: str = "foo") -> SearchQuery:
    return SearchQuery(keyword=keyword, root=root)


# ---------------------------------------------------------------------------
# 通常結果


async def test_panel_builds_files_and_matches_sections(tmp_path: Path) -> None:
    """🔵 Files/Matches セクションが件数表示で構築される。"""
    query = _make_query(tmp_path)
    file_hits = (
        FileNameHit(path=Path("a.py")),
        FileNameHit(path=Path("sub/b.py")),
    )
    grep_hits = (
        GrepHit(
            path=Path("a.py"),
            line=10,
            before=("ctx1", "ctx2"),
            matched="hit line",
            after=("after1", "after2"),
        ),
    )
    result = SearchResult(
        query=query,
        file_name_hits=file_hits,
        grep_hits=grep_hits,
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        files_header = panel.query_one("#files-header", Static)
        matches_header = panel.query_one("#matches-header", Static)
        files_list = panel.query_one("#files", OptionList)
        matches_list = panel.query_one("#matches", OptionList)

        assert "Files (2)" in _static_text(files_header)
        assert "Matches (1)" in _static_text(matches_header)
        assert files_list.option_count == 2
        assert matches_list.option_count == 1

        keyword_header = panel.query_one("#keyword-header", Static)
        assert "foo" in _static_text(keyword_header)


async def test_panel_truncated_shows_more_suffix(tmp_path: Path) -> None:
    """🔵 truncated=True で `+N more` がヘッダに付く。"""
    query = SearchQuery(keyword="x", root=tmp_path, max_files=2, max_matches=2)
    file_hits = (FileNameHit(path=Path("a")), FileNameHit(path=Path("b")))
    grep_hits = (
        GrepHit(path=Path("a"), line=1, before=(), matched="m", after=()),
        GrepHit(path=Path("b"), line=2, before=(), matched="n", after=()),
    )
    result = SearchResult(
        query=query,
        file_name_hits=file_hits,
        grep_hits=grep_hits,
        file_name_truncated=True,
        grep_truncated=True,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        files_header = _static_text(panel.query_one("#files-header", Static))
        matches_header = _static_text(panel.query_one("#matches-header", Static))
        assert "Files (2+)" in files_header
        assert "more" in files_header
        assert "Matches (2+)" in matches_header
        assert "more" in matches_header


async def test_panel_zero_results(tmp_path: Path) -> None:
    """🔵 0件結果: Files (0) / Matches (0) で空 OptionList。"""
    query = _make_query(tmp_path)
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        files_header = _static_text(panel.query_one("#files-header", Static))
        matches_header = _static_text(panel.query_one("#matches-header", Static))
        assert "Files (0)" in files_header
        assert "Matches (0)" in matches_header
        assert panel.query_one("#files", OptionList).option_count == 0
        assert panel.query_one("#matches", OptionList).option_count == 0


# ---------------------------------------------------------------------------
# エラー結果


async def test_panel_error_shows_install_instructions(tmp_path: Path) -> None:
    """🔵 error 時: install 手順表示、Files/Matches 非描画。"""
    query = _make_query(tmp_path)
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
        error="ripgrep not found",
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        # error 用 Static が表示されている
        error_static = panel.query_one("#error-message", Static)
        text = _static_text(error_static)
        assert "ripgrep" in text
        # macOS / Linux / Windows 行が含まれる
        macos_static = panel.query_one("#install-macos", Static)
        linux_static = panel.query_one("#install-linux", Static)
        windows_static = panel.query_one("#install-windows", Static)
        assert "brew" in _static_text(macos_static)
        assert "apt" in _static_text(linux_static) or "dnf" in _static_text(
            linux_static
        )
        assert "winget" in _static_text(windows_static)

        # Files/Matches セクションは display=False
        files_header = panel.query_one("#files-header", Static)
        matches_list = panel.query_one("#matches", OptionList)
        assert files_header.display is False
        assert matches_list.display is False


async def test_panel_error_recovers_to_normal_result(tmp_path: Path) -> None:
    """🔵 error → 通常結果の遷移で Files/Matches が再表示される。"""
    query = _make_query(tmp_path)
    err = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
        error="rg missing",
    )
    ok = SearchResult(
        query=query,
        file_name_hits=(FileNameHit(path=Path("a.py")),),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(err)
        await pilot.pause()
        panel.update(ok)
        await pilot.pause()

        files_header = panel.query_one("#files-header", Static)
        files_list = panel.query_one("#files", OptionList)
        error_static = panel.query_one("#error-message", Static)
        assert files_header.display is True
        assert files_list.display is True
        assert files_list.option_count == 1
        assert error_static.display is False


# ---------------------------------------------------------------------------
# Jump message


async def test_file_hit_enter_posts_jump_with_none_line(tmp_path: Path) -> None:
    """🔵 FileNameHit Enter → Jump(path, line=None) を post。"""
    query = _make_query(tmp_path)
    file_hits = (FileNameHit(path=Path("a.py")),)
    result = SearchResult(
        query=query,
        file_name_hits=file_hits,
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        received: list[tuple[Path, int | None]] = []
        original = panel.post_message

        def capture(msg):  # type: ignore[no-untyped-def]
            if isinstance(msg, SearchResultPanel.Jump):
                received.append((msg.path, msg.line))
            return original(msg)

        panel.post_message = capture  # type: ignore[assignment]

        files_list = panel.query_one("#files", OptionList)
        files_list.focus()
        files_list.highlighted = 0
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        assert len(received) == 1
        path, line = received[0]
        # path は root と結合された絶対パス
        assert path == (tmp_path / "a.py")
        assert line is None


async def test_grep_hit_enter_posts_jump_with_line(tmp_path: Path) -> None:
    """🔵 GrepHit Enter → Jump(path, line=<int>)。1-based。"""
    query = _make_query(tmp_path)
    grep_hits = (
        GrepHit(
            path=Path("src/x.py"),
            line=42,
            before=("a", "b"),
            matched="found",
            after=("c", "d"),
        ),
    )
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=grep_hits,
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        received: list[tuple[Path, int | None]] = []
        original = panel.post_message

        def capture(msg):  # type: ignore[no-untyped-def]
            if isinstance(msg, SearchResultPanel.Jump):
                received.append((msg.path, msg.line))
            return original(msg)

        panel.post_message = capture  # type: ignore[assignment]

        matches_list = panel.query_one("#matches", OptionList)
        matches_list.focus()
        matches_list.highlighted = 0
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()

        assert len(received) == 1
        path, line = received[0]
        assert path == (tmp_path / "src/x.py")
        assert line == 42


# ---------------------------------------------------------------------------
# update() 連続呼び出し


async def test_update_clears_previous_options(tmp_path: Path) -> None:
    """🔵 update() を続けて呼ぶと前回 option がクリアされる。"""
    query = _make_query(tmp_path)
    first = SearchResult(
        query=query,
        file_name_hits=(
            FileNameHit(path=Path("a.py")),
            FileNameHit(path=Path("b.py")),
            FileNameHit(path=Path("c.py")),
        ),
        grep_hits=(
            GrepHit(path=Path("a.py"), line=1, before=(), matched="m", after=()),
            GrepHit(path=Path("b.py"), line=2, before=(), matched="n", after=()),
        ),
        file_name_truncated=False,
        grep_truncated=False,
    )
    second = SearchResult(
        query=query,
        file_name_hits=(FileNameHit(path=Path("z.py")),),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(first)
        await pilot.pause()
        assert panel.query_one("#files", OptionList).option_count == 3
        assert panel.query_one("#matches", OptionList).option_count == 2

        panel.update(second)
        await pilot.pause()
        files_list = panel.query_one("#files", OptionList)
        matches_list = panel.query_one("#matches", OptionList)
        assert files_list.option_count == 1
        assert matches_list.option_count == 0
        # 残存していないことを label から確認
        labels = [_label(files_list.get_option_at_index(i)) for i in range(1)]
        assert all("a.py" not in s for s in labels)


# ---------------------------------------------------------------------------
# Match 表示フォーマット


async def test_match_option_label_includes_context_and_header(tmp_path: Path) -> None:
    """🔵 Match項目: `path:line` ヘッダ + before2行 + matched + after2行。"""
    query = _make_query(tmp_path)
    grep_hits = (
        GrepHit(
            path=Path("file.py"),
            line=12,
            before=("before-1", "before-2"),
            matched="matched-line",
            after=("after-1", "after-2"),
        ),
    )
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=grep_hits,
        file_name_truncated=False,
        grep_truncated=False,
    )

    app = _Host(root=tmp_path)
    async with app.run_test() as pilot:
        panel = app.query_one(SearchResultPanel)
        panel.update(result)
        await pilot.pause()

        matches_list = panel.query_one("#matches", OptionList)
        opt = matches_list.get_option_at_index(0)
        text = _label(opt)
        # ヘッダ
        assert "file.py:12" in text
        # before/matched/after
        assert "before-1" in text
        assert "before-2" in text
        assert "matched-line" in text
        assert "after-1" in text
        assert "after-2" in text
