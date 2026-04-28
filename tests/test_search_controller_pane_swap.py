"""TASK-009 tests: SearchController の右ペイン差し替えテスト.

🔵 PRD §5.1: enter_search_mode / exit_search_mode で `#right` Vertical 内の
`#git` と `#search-result` を mount/remove で入れ替える。`#ai` は触らない。

テストでは GitInfoPanel そのものをマウントせず、id="git" のダミー Static を
factory で生成して差し替え動作のみを検証する (GitInfoService を介さない単体)。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

from aidd_fv.commands.tui_search_state import SearchController
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from aidd_fv.services.search_service import (
    FileNameHit,
    SearchQuery,
    SearchResult,
)

pytestmark = pytest.mark.xdist_group("textual_pilot_f")


# ---------------------------------------------------------------------------
# Helpers


class _FakeGit(Static):
    """🔵 Intent: GitInfoPanel の代わりに使う最小ダミー (id=git)。"""

    def __init__(self) -> None:
        super().__init__("git-fake", id="git")


class _FakeAI(Static):
    """🔵 Intent: AIChatPanel の代わりに使う最小ダミー (id=ai)。"""

    def __init__(self) -> None:
        super().__init__("ai-fake", id="ai")


class _Host(App[None]):
    """🔵 Pilot で SearchController を駆動する最小 App。

    `#right` Vertical の中に #git → #ai の順で 2 つの子を mount し、
    既存レイアウト構造を再現する。
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="right"):
            yield _FakeGit()
            yield _FakeAI()


def _make_result(keyword: str, n_files: int = 0) -> SearchResult:
    """🔵 SearchResult を作るユーティリティ (file 件数で update 反映を観測)。"""
    query = SearchQuery(keyword=keyword, root=Path("/tmp"))
    hits = tuple(FileNameHit(path=Path(f"f{i}.py")) for i in range(n_files))
    return SearchResult(
        query=query,
        file_name_hits=hits,
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
        error=None,
    )


# ---------------------------------------------------------------------------
# Tests


async def test_enter_search_mode_mounts_search_result_and_removes_git(
    tmp_path: Path,
) -> None:
    """🔵 初期状態 (#git のみ) → #git が消えて #search-result が mount される。"""
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        result = _make_result("hello", n_files=1)
        controller.enter_search_mode(result)
        await pilot.pause()
        await pilot.pause()
        # #git が消え #search-result が mount されている
        assert len(app.query("#git")) == 0
        panel = app.query_one("#search-result", SearchResultPanel)
        # #ai より前に位置している (children の順序確認)
        right = app.query_one("#right", Vertical)
        ids = [c.id for c in right.children]
        assert ids == ["search-result", "ai"]
        # update が反映されている (files OptionList のオプション数)
        files = panel.query_one("#files")
        assert files.option_count == 1  # type: ignore[attr-defined]


async def test_re_enter_only_updates_existing_panel(tmp_path: Path) -> None:
    """🔵 検索中再呼び出しは mount/remove せず update のみ。"""
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        controller.enter_search_mode(_make_result("hello", n_files=1))
        await pilot.pause()
        panel_first = app.query_one("#search-result", SearchResultPanel)
        # 2回目: 別 result。同じ panel インスタンスのまま update される
        controller.enter_search_mode(_make_result("world", n_files=3))
        await pilot.pause()
        panel_second = app.query_one("#search-result", SearchResultPanel)
        assert panel_first is panel_second  # 同一インスタンス
        files = panel_second.query_one("#files")
        assert files.option_count == 3  # type: ignore[attr-defined]


async def test_exit_search_mode_remounts_git(tmp_path: Path) -> None:
    """🔵 exit で #search-result が消え #git が #ai の前に再 mount。"""
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        controller.enter_search_mode(_make_result("hello"))
        await pilot.pause()
        controller.exit_search_mode()
        await pilot.pause()
        assert len(app.query("#search-result")) == 0
        right = app.query_one("#right", Vertical)
        ids = [c.id for c in right.children]
        assert ids == ["git", "ai"]


async def test_exit_when_not_active_is_noop(tmp_path: Path) -> None:
    """🔵 検索モードに入っていない時の exit は noop (例外を出さない)。"""
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        # 何もしない exit (子構造は変わらない)
        controller.exit_search_mode()
        await pilot.pause()
        right = app.query_one("#right", Vertical)
        ids = [c.id for c in right.children]
        assert ids == ["git", "ai"]
        assert controller._active is False


async def test_enter_keeps_right_display_false(tmp_path: Path) -> None:
    """🔵 #right が display=False でも、子の差し替えは行われ display 状態維持。"""
    app = _Host()
    async with app.run_test() as pilot:
        right = app.query_one("#right", Vertical)
        right.display = False
        await pilot.pause()
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        controller.enter_search_mode(_make_result("hello"))
        await pilot.pause()
        # display 状態は維持されている
        assert right.display is False
        # 子は差し替わっている
        ids = [c.id for c in right.children]
        assert ids == ["search-result", "ai"]


async def test_ai_panel_unchanged_across_swap(tmp_path: Path) -> None:
    """🔵 AIChatPanel(#ai) の位置・インスタンスが差し替え前後で変わらない。"""
    app = _Host()
    async with app.run_test() as pilot:
        ai_before = app.query_one("#ai", _FakeAI)
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        controller.enter_search_mode(_make_result("hello"))
        await pilot.pause()
        ai_mid = app.query_one("#ai", _FakeAI)
        assert ai_mid is ai_before
        controller.exit_search_mode()
        await pilot.pause()
        ai_after = app.query_one("#ai", _FakeAI)
        assert ai_after is ai_before
        # 末尾位置維持
        right = app.query_one("#right", Vertical)
        assert right.children[-1] is ai_before


async def test_mount_before_ai_then_remove_old(tmp_path: Path) -> None:
    """🔵 mount(before=#ai) → 旧 panel remove の順序になっている (ちらつき最小化)。

    順序の保証は children 経過 ID の中間スナップショットでは難しいが、
    結果として #ai が常に存在する事を確認する。
    """
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=lambda: _FakeGit(),
        )
        # enter
        controller.enter_search_mode(_make_result("hello"))
        await pilot.pause()
        assert len(app.query("#ai")) == 1
        # exit
        controller.exit_search_mode()
        await pilot.pause()
        assert len(app.query("#ai")) == 1


async def test_enter_search_mode_without_factory_still_mounts(
    tmp_path: Path,
) -> None:
    """🟡 git_panel_factory=None でも enter_search_mode は動く (#git remove のみ)。

    (TuiApp 統合前のスタンドアロン用 / 011 で factory 渡す前の中間状態)。
    """
    app = _Host()
    async with app.run_test() as pilot:
        controller = SearchController(
            app=app,
            service=object(),  # type: ignore[arg-type]
            root=tmp_path,
            git_panel_factory=None,
        )
        controller.enter_search_mode(_make_result("hello"))
        await pilot.pause()
        # #git は消え #search-result が mount される
        assert len(app.query("#git")) == 0
        assert len(app.query("#search-result")) == 1
        # exit: factory がないので #git は復元しない (search-result だけ remove)
        controller.exit_search_mode()
        await pilot.pause()
        assert len(app.query("#search-result")) == 0
