"""Tests for GitInfoPanel.WorktreeChanged Message and on_select_changed handler.

🔵 PRD FR-03: ヘッダ Select の値変更時に WorktreeChanged Message を発火する。
- 値が変わった場合のみ post / 同値はスキップ
- Select.BLANK はスキップ
- select.prevent(Select.Changed) 中は Changed 自体が抑制される

本ファイルは test_git_info_panel_select.py から WorktreeChanged 系 5 件を
分離したもの。フィクスチャ / monkeypatch ヘルパは独立性優先で複製している。
"""

from __future__ import annotations

from pathlib import Path

from textual.widgets import Select

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.git_info import (
    GitStatus,
    NotAGitRepoError,
    Worktree,
)


# ---------------------------------------------------------------------------
# Fakes


class FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル。"""

    def __init__(
        self,
        *,
        is_repo: bool = True,
        branch: str = "main",
        status_short: str = "",
    ) -> None:
        self._is_repo = is_repo
        self._branch = branch
        self._status_short = status_short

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

    def get_diff(self, cwd, path, *, scope="unstaged"):
        del cwd, path, scope
        return ""

    def get_status(self, cwd: Path) -> GitStatus:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return GitStatus(branch=self._branch, status_short=self._status_short)


class FakeFileIO:
    def read_text(self, path):
        from aidd_fv.services.file_io import FileContent

        return FileContent(
            path=path, content="", newline="\n", size=0, language_hint=None
        )

    def write_text(self, path, content, newline):
        del path, content, newline

    def launch_editor(self, path):
        del path
        return 0


# ---------------------------------------------------------------------------
# Helpers


def _patch_worktrees(monkeypatch, items: list[Worktree]) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_worktrees",
        lambda cwd: items,
    )


def _patch_worktree_kind(monkeypatch, kind: str | None) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: kind,
    )


def _patch_list_changed_files(monkeypatch) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: [],
    )


# ---------------------------------------------------------------------------
# Tests


async def test_worktree_changed_posted_when_value_changes(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 FR-03: Select 値を別 worktree に変えると WorktreeChanged が 1 回 post される。

    Pilot.app のメッセージキューでは捕まえにくいため、panel.post_message を
    spy で wrap する方式 (FileChosen の既存テストと同じ手法) を採用する。
    """
    main = tmp_path / "main"
    main.mkdir()
    linked = tmp_path / "linked"
    linked.mkdir()
    items = [
        Worktree(
            path=main.resolve(),
            branch="main",
            is_detached=False,
            is_main=True,
            head="aaaaaaa1234",
        ),
        Worktree(
            path=linked.resolve(),
            branch="feat",
            is_detached=False,
            is_main=False,
            head="bbbbbbb1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="main")
    fio = FakeFileIO()
    app = TuiApp(root_path=main, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        captured: list[GitInfoPanel.WorktreeChanged] = []
        original_post = panel.post_message

        def _spy(msg):
            if isinstance(msg, GitInfoPanel.WorktreeChanged):
                captured.append(msg)
            return original_post(msg)

        panel.post_message = _spy  # type: ignore[method-assign]
        # 🔵 main → linked に切替: WorktreeChanged が 1 回 post されるはず。
        select = panel.query_one("#git-header-select", Select)
        select.value = str(linked.resolve())
        await pilot.pause()
        assert len(captured) == 1
        assert captured[0].new_path == Path(str(linked.resolve()))
        assert captured[0].old_path == main.resolve()


async def test_worktree_changed_paths_are_correct(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-03: Message の new_path / old_path が Path として正しい。"""
    main = tmp_path / "main"
    main.mkdir()
    linked = tmp_path / "linked"
    linked.mkdir()
    items = [
        Worktree(
            path=main.resolve(),
            branch="main",
            is_detached=False,
            is_main=True,
            head="aaaaaaa1234",
        ),
        Worktree(
            path=linked.resolve(),
            branch="feat",
            is_detached=False,
            is_main=False,
            head="bbbbbbb1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="main")
    fio = FakeFileIO()
    app = TuiApp(root_path=main, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        captured: list[GitInfoPanel.WorktreeChanged] = []
        original_post = panel.post_message

        def _spy(msg):
            if isinstance(msg, GitInfoPanel.WorktreeChanged):
                captured.append(msg)
            return original_post(msg)

        panel.post_message = _spy  # type: ignore[method-assign]
        select = panel.query_one("#git-header-select", Select)
        select.value = str(linked.resolve())
        await pilot.pause()
        assert len(captured) == 1
        msg = captured[0]
        assert isinstance(msg.new_path, Path)
        assert isinstance(msg.old_path, Path)
        assert msg.new_path == Path(str(linked.resolve()))
        # old_path は変更時点の panel._cwd (= main)
        assert msg.old_path == main.resolve()


async def test_worktree_changed_skipped_when_same_value(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 FR-03: 現在値と同じ値が選ばれた場合は Message が発火しない。"""
    main = tmp_path / "main"
    main.mkdir()
    items = [
        Worktree(
            path=main.resolve(),
            branch="main",
            is_detached=False,
            is_main=True,
            head="aaaaaaa1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="main")
    fio = FakeFileIO()
    app = TuiApp(root_path=main, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        captured: list[GitInfoPanel.WorktreeChanged] = []
        original_post = panel.post_message

        def _spy(msg):
            if isinstance(msg, GitInfoPanel.WorktreeChanged):
                captured.append(msg)
            return original_post(msg)

        panel.post_message = _spy  # type: ignore[method-assign]
        # 🔵 同じ値を再代入 → Changed が起きても Message は post されない。
        select = panel.query_one("#git-header-select", Select)
        # 直接 on_select_changed を呼ぶ: value が現在 _cwd と同一のケース。
        from textual.widgets import Select as _Select

        event = _Select.Changed(select=select, value=str(main.resolve()))
        panel.on_select_changed(event)
        await pilot.pause()
        assert captured == []


async def test_worktree_changed_skipped_when_value_blank(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 FR-03: event.value が Select.BLANK のときは Message を post しない。"""
    main = tmp_path / "main"
    main.mkdir()
    items = [
        Worktree(
            path=main.resolve(),
            branch="main",
            is_detached=False,
            is_main=True,
            head="aaaaaaa1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="main")
    fio = FakeFileIO()
    app = TuiApp(root_path=main, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        captured: list[GitInfoPanel.WorktreeChanged] = []
        original_post = panel.post_message

        def _spy(msg):
            if isinstance(msg, GitInfoPanel.WorktreeChanged):
                captured.append(msg)
            return original_post(msg)

        panel.post_message = _spy  # type: ignore[method-assign]
        select = panel.query_one("#git-header-select", Select)
        from textual.widgets import Select as _Select

        event = _Select.Changed(select=select, value=_Select.BLANK)
        panel.on_select_changed(event)
        await pilot.pause()
        assert captured == []


async def test_worktree_changed_not_fired_under_prevent(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 FR-03: select.prevent(Select.Changed) ブロック内では Changed が
    発火しない (Textual の prevent 機構を信頼)。"""
    main = tmp_path / "main"
    main.mkdir()
    linked = tmp_path / "linked"
    linked.mkdir()
    items = [
        Worktree(
            path=main.resolve(),
            branch="main",
            is_detached=False,
            is_main=True,
            head="aaaaaaa1234",
        ),
        Worktree(
            path=linked.resolve(),
            branch="feat",
            is_detached=False,
            is_main=False,
            head="bbbbbbb1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="main")
    fio = FakeFileIO()
    app = TuiApp(root_path=main, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        captured: list[GitInfoPanel.WorktreeChanged] = []
        original_post = panel.post_message

        def _spy(msg):
            if isinstance(msg, GitInfoPanel.WorktreeChanged):
                captured.append(msg)
            return original_post(msg)

        panel.post_message = _spy  # type: ignore[method-assign]
        select = panel.query_one("#git-header-select", Select)
        with select.prevent(Select.Changed):
            select.value = str(linked.resolve())
        await pilot.pause()
        assert captured == []
