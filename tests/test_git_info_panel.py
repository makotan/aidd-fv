"""Tests for GitInfoPanel and Diff tab integration (TASK-009).

GitInfoPanel は branch + status -s を表示する右上ウィジェット。
Ctrl+G と FileViewPane.Saved 受信時に refresh_status が呼ばれる。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from rich.text import Text
from textual.widgets import TabbedContent, TextArea

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError


def _renderable_text(panel: GitInfoPanel) -> str:
    """🔵 Intent: Static の元コンテンツ (name-mangled `_Static__content`) を
    文字列で取り出す。Text の場合は .plain を返す。"""
    r = getattr(panel, "_Static__content", None)
    if isinstance(r, Text):
        return r.plain
    return str(r)


def _diff_renderable(pane: FileViewPane):
    """🟡 Intent: TASK-010 — Diff タブは DiffView Widget に置換されたため、
    DiffView._last_renderable を読み出す。フォールバック表示は str
    ("Not a git repository" / "No changes" / "Binary file") が入る。"""
    diff_view = pane.query_one("#diff-view", DiffView)
    return diff_view._last_renderable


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
        self.get_status_calls: list[Path] = []
        self.get_diff_calls: list[tuple[Path, Path]] = []
        self.is_repo_calls: list[Path] = []

    def is_git_repo(self, cwd: Path) -> bool:
        self.is_repo_calls.append(cwd)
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
        # 🟡 Intent: TASK-010 — DiffView は scope keyword 付きで呼ぶ。既存 test
        # との互換のため (cwd, path) tuple のみ記録する。
        del scope
        self.get_diff_calls.append((cwd, path))
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return self._diff

    def get_status(self, cwd: Path) -> GitStatus:
        self.get_status_calls.append(cwd)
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


def _make_content(path: Path, text: str, newline: str = "\n") -> FileContent:
    return FileContent(
        path=path,
        content=text,
        newline=newline,
        size=len(text.encode("utf-8")),
        language_hint=None,
    )


# ---------------------------------------------------------------------------
# GitInfoPanel rendering


async def test_panel_shows_branch_and_empty_status_clean_repo(
    tmp_path: Path,
) -> None:
    git = FakeGitInfo(branch="main", status_short="")
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        text = _renderable_text(panel)
        assert "main" in text
        # status_short が空のときはブランチ行のみ
        assert text.strip() == "main"


async def test_panel_includes_status_short_when_dirty(tmp_path: Path) -> None:
    git = FakeGitInfo(branch="feature/x", status_short=" M file.txt")
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        text = _renderable_text(panel)
        assert "feature/x" in text
        assert " M file.txt" in text


async def test_panel_shows_not_a_git_repo_for_non_git(tmp_path: Path) -> None:
    git = FakeGitInfo(is_repo=False)
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        text = _renderable_text(panel)
        assert "not a git repo" in text


async def test_ctrl_g_refreshes_status(tmp_path: Path) -> None:
    git = FakeGitInfo(branch="main", status_short="")
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        before = len(git.get_status_calls)
        await pilot.press("ctrl+g")
        await pilot.pause()
        after = len(git.get_status_calls)
        assert after > before


async def test_save_triggers_git_panel_refresh(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(branch="main", status_short="")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        before = len(git.get_status_calls)

        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        ta.text = "edited"
        await pilot.pause()
        await pilot.press("ctrl+s")
        await pilot.pause()
        # 保存成功 -> Saved 発火 -> GitInfoPanel.refresh_status 経由で
        # get_status が再度呼ばれる。
        after = len(git.get_status_calls)
        assert after > before


# ---------------------------------------------------------------------------
# Diff tab


async def test_diff_tab_initial_shows_placeholder(tmp_path: Path) -> None:
    """起動直後 (ファイル未選択) で Diff タブを開いても show_diff は呼ばれない
    (current_path が None のため)。プレースホルダ Static のままである。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # 未選択時は get_diff が呼ばれない
        assert git.get_diff_calls == []


async def test_diff_tab_renders_syntax_for_changed_file(tmp_path: Path) -> None:
    """🟡 TASK-010 — DiffView 経由の描画になり、Syntax ではなく
    Group(header, body) が _last_renderable に入る。get_diff が呼ばれて
    fallback メッセージにならず、内部 hunks キャッシュが空でないことを確認。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    diff_text = (
        "diff --git a/a.txt b/a.txt\n"
        "index 1..2 100644\n"
        "--- a/a.txt\n"
        "+++ b/a.txt\n"
        "@@ -1 +1 @@\n"
        "-hello\n"
        "+hello world\n"
    )
    git = FakeGitInfo(branch="main", status_short=" M a.txt", diff=diff_text)
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        diff_view = pane.query_one("#diff-view", DiffView)
        # 🔵 git.get_diff が呼ばれ hunks キャッシュが populate されている。
        assert git.get_diff_calls != []
        assert diff_view._hunks_cache is not None
        assert len(diff_view._hunks_cache) >= 1
        # フォールバック文字列ではない (Group が入っている)。
        rend = _diff_renderable(pane)
        assert rend not in {"No changes", "Not a git repository", "Binary file"}


async def test_diff_tab_no_changes_message(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(branch="main", status_short="", diff="")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # 🟡 TASK-010 — DiffView は str "No changes" を update する。
        rend = _diff_renderable(pane)
        assert rend == "No changes"


async def test_diff_tab_not_a_git_repo_message(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(is_repo=False)
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # 🟡 TASK-010 — DiffView は str "Not a git repository" を update する。
        rend = _diff_renderable(pane)
        assert rend == "Not a git repository"


# ---------------------------------------------------------------------------
# Integration test against a real git repo (verifies real GitInfoService path).


async def test_panel_with_real_git_repo(git_repo: Path) -> None:
    """git_repo フィクスチャ (main / clean) で GitInfoPanel が branch を出す。"""
    fio = FakeFileIO()
    app = TuiApp(root_path=git_repo, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        text = _renderable_text(panel)
        assert "main" in text


async def test_panel_with_real_git_repo_dirty_status(git_repo: Path) -> None:
    """変更ファイルがあると status_short の `" M file.txt"` 形式が含まれる。"""
    # file.txt を変更してコミットなし状態にする
    (git_repo / "file.txt").write_text("changed\n")
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }
    # status -s が `" M file.txt"` を出すかは git の一般動作。
    subprocess.run(
        ["git", "status", "-s"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    fio = FakeFileIO()
    app = TuiApp(root_path=git_repo, agent=None, show_hidden=False, fio=fio)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        text = _renderable_text(panel)
        assert "main" in text
        assert "file.txt" in text
        assert "M" in text
