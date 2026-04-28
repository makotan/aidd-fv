"""TASK-002 (view-diff-history-nav): FileViewPane 履歴ボタンレイアウト/公開API。

🔵 Intent: PRD §3.1 F-8 — FileViewPane に履歴ナビゲーション用ボタン
(◀ `#history-back` / ▶ `#history-forward`) を追加する。
TabbedContent と Horizontal で並列配置され、`set_history_buttons_enabled`
公開メソッドで disabled 状態を制御できることを検証する。

加えて、既存 View タブ (`#text-area`) と Diff タブ (`#diff-view`) が
non-regression として引き続き表示できることを確認する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from textual.widgets import Button, TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


class FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル。"""

    def __init__(
        self,
        *,
        is_repo: bool = True,
        branch: str = "main",
        status_short: str = "",
        diff: str = "",
    ) -> None:
        self._is_repo = is_repo
        self._branch = branch
        self._status_short = status_short
        self._diff = diff
        self.get_diff_calls: list[dict[str, Any]] = []

    def is_git_repo(self, cwd: Path) -> bool:
        return self._is_repo

    def get_branch(self, cwd: Path) -> str:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return self._branch

    def get_status_short(self, cwd: Path) -> str:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return self._status_short

    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str:
        self.get_diff_calls.append({"cwd": cwd, "path": path, "scope": scope})
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return self._diff

    def get_status(self, cwd: Path) -> GitStatus:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return GitStatus(branch=self._branch, status_short=self._status_short)


class FakeFileIO:
    """🔵 FileIOService Protocol を満たすテスト用ダブル。"""

    def __init__(
        self,
        *,
        content_map: dict[Path, FileContent] | None = None,
    ) -> None:
        self._content_map = content_map or {}
        self.write_calls: list[tuple[Path, str, str]] = []

    def read_text(self, path: Path) -> FileContent:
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
        return 0


# ---------------------------------------------------------------------------
# 履歴ボタンの存在 / 初期 disabled


async def test_history_buttons_are_mounted(tmp_path: Path) -> None:
    """🔵 #history-back / #history-forward が FileViewPane 配下にマウントされる。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        assert isinstance(back, Button)
        assert isinstance(forward, Button)


async def test_history_buttons_disabled_initially(tmp_path: Path) -> None:
    """🔵 PRD §3.1 F-8: 履歴未操作時は両ボタンとも disabled。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        assert back.disabled is True
        assert forward.disabled is True


# ---------------------------------------------------------------------------
# set_history_buttons_enabled 公開API


async def test_set_history_buttons_enabled_back_only(tmp_path: Path) -> None:
    """🔵 set_history_buttons_enabled(back=True, forward=False) で
    #history-back のみ enabled になる。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        pane.set_history_buttons_enabled(back=True, forward=False)
        await pilot.pause()
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        assert back.disabled is False
        assert forward.disabled is True


async def test_set_history_buttons_enabled_forward_only(tmp_path: Path) -> None:
    """🔵 set_history_buttons_enabled(back=False, forward=True) で
    #history-forward のみ enabled になる。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        pane.set_history_buttons_enabled(back=False, forward=True)
        await pilot.pause()
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        assert back.disabled is True
        assert forward.disabled is False


async def test_set_history_buttons_enabled_both(tmp_path: Path) -> None:
    """🔵 両方 True/False に切替できる。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        pane.set_history_buttons_enabled(back=True, forward=True)
        await pilot.pause()
        back = pane.query_one("#history-back", Button)
        forward = pane.query_one("#history-forward", Button)
        assert back.disabled is False
        assert forward.disabled is False
        # 戻す
        pane.set_history_buttons_enabled(back=False, forward=False)
        await pilot.pause()
        assert back.disabled is True
        assert forward.disabled is True


# ---------------------------------------------------------------------------
# Defensive: 未マウント時の呼出は例外にしない


def test_set_history_buttons_enabled_before_mount_is_safe(tmp_path: Path) -> None:
    """🔵 compose 直前 (未マウント) の呼出は例外を投げない (defensive)。"""
    fio = FakeFileIO()
    git = FakeGitInfo()
    pane = FileViewPane(fio=fio, git=git, cwd=tmp_path, id="view")
    # マウント前: query_one はエラーを投げるはずだが、API は吸収する。
    pane.set_history_buttons_enabled(back=True, forward=True)
    pane.set_history_buttons_enabled(back=False, forward=False)


# ---------------------------------------------------------------------------
# Non-regression: 既存 View / Diff タブが破壊されない


async def test_text_area_still_queryable(tmp_path: Path) -> None:
    """🔵 既存テスト互換: #text-area が引き続きクエリ可能。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        # AnnotatedTextArea (id="text-area") の存在確認。
        text_area = pane.query_one("#text-area")
        assert text_area is not None


async def test_tabbed_content_uses_full_view_pane_width(tmp_path: Path) -> None:
    """🔵 view-diff-header-bar: TabbedContent が `#view` ペインの全幅を占有する。

    Plan: view-diff-header-bar で 2 段構成 (titlebar 行 + tabs 行) に切り替えた
    結果、tabs は同じ行に history-buttons を持たず、`#view` の content 領域の
    全幅 (border 1 セル分のみ控除) を占有する。`view.content_region.width - 1`
    以上を strict 条件として退行ガードする。
    """
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#view")
        tabs = pilot.app.query_one("#tabs", TabbedContent)
        history_buttons = pilot.app.query_one("#history-buttons")

        expected_min = view.content_region.width - 1
        assert tabs.region.width >= expected_min, (
            f"#tabs width ({tabs.region.width}) should occupy "
            f"view.content_region.width ({view.content_region.width}) "
            f"minus at most 1 cell, expected ≥ {expected_min}"
        )
        assert history_buttons.region.width >= 1, (
            f"#history-buttons region.width={history_buttons.region.width} "
            "expected >= 1"
        )


async def test_diff_tab_still_renders_diff_view(tmp_path: Path) -> None:
    """🔵 Non-regression: Diff タブをアクティブにしても DiffView が表示される。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(branch="main", status_short=" M a.txt", diff="")
    fio = FakeFileIO(
        content_map={
            target: FileContent(
                path=target,
                content="hello",
                newline="\n",
                size=5,
                language_hint=None,
            )
        }
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        view = pane.query_one("#diff-view", DiffView)
        assert isinstance(view, DiffView)
