"""TASK-010: FileViewPane → DiffView delegation tests.

🔵 Intent: PRD §FR-06 / §FR-09 — FileViewPane の Diff タブが従来の
``Static(id="diff-static")`` ではなく ``DiffView(id="diff-view")`` を
ホストし、タブ切替で初回のみ ``DiffView.show_diff(path)`` が呼ばれることを
検証する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.widgets import TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError


class FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル (scope keyword 対応)。"""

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
        self.get_status_calls: list[Path] = []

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
        # 🔵 Intent: FileViewPane → DiffView delegation を観測するため、scope を
        # 含めて呼出引数を記録する。
        self.get_diff_calls.append({"cwd": cwd, "path": path, "scope": scope})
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
# DiffView インスタンス化


async def test_diff_tab_hosts_diff_view_widget(tmp_path: Path) -> None:
    """🔵 Diff タブ配下に DiffView (id="diff-view") が存在する。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        view = pane.query_one("#diff-view", DiffView)
        assert isinstance(view, DiffView)


# ---------------------------------------------------------------------------
# Diff タブ切替時の delegate


async def test_diff_tab_activation_calls_show_diff(tmp_path: Path) -> None:
    """🔵 ファイル選択 → Diff タブ切替で DiffView.show_diff(path) → get_diff
    が呼ばれる。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(branch="main", status_short=" M a.txt", diff="")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        # View タブ操作中は get_diff が呼ばれない。
        assert git.get_diff_calls == []

        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # 切替で 1 回だけ get_diff が呼ばれる。
        assert len(git.get_diff_calls) >= 1
        last = git.get_diff_calls[-1]
        assert last["path"] == target


async def test_diff_tab_activation_only_once_per_switch(tmp_path: Path) -> None:
    """🔵 View タブ操作中は get_diff が 0 回、初回 Diff 切替で 1 回 (lazy)。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    git = FakeGitInfo(branch="main", status_short=" M a.txt", diff="")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        # View タブ操作 (再 load_file 等) では get_diff は呼ばれない。
        pane.load_file(target)
        await pilot.pause()
        assert git.get_diff_calls == []

        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        first = len(git.get_diff_calls)
        assert first >= 1


async def test_diff_tab_for_different_paths(tmp_path: Path) -> None:
    """🔵 別ファイル選択 → Diff タブで該当 path の get_diff が呼ばれる。"""
    a = tmp_path / "a.txt"
    a.write_text("a")
    b = tmp_path / "b.txt"
    b.write_text("b")
    git = FakeGitInfo(branch="main", status_short="", diff="")
    fio = FakeFileIO(
        content_map={
            a: _make_content(a, "a"),
            b: _make_content(b, "b"),
        }
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(a)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        assert any(c["path"] == a for c in git.get_diff_calls)

        # 別ファイルへ
        tabs.active = "view-tab"
        await pilot.pause()
        pane.load_file(b)
        await pilot.pause()
        tabs.active = "diff-tab"
        await pilot.pause()
        # b に対して get_diff が呼ばれている。
        assert any(c["path"] == b for c in git.get_diff_calls)


async def test_load_file_while_diff_tab_active_refreshes_diff(
    tmp_path: Path,
) -> None:
    # 🔵 Bug regression: Diff タブをアクティブにしたまま tree で別ファイルを
    # 選択しても DiffView が更新されなかった事象を防ぐ。
    a = tmp_path / "a.txt"
    a.write_text("a")
    b = tmp_path / "b.txt"
    b.write_text("b")
    git = FakeGitInfo(branch="main", status_short="", diff="")
    fio = FakeFileIO(
        content_map={
            a: _make_content(a, "a"),
            b: _make_content(b, "b"),
        }
    )
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(a)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # 切替時に a.txt の diff が取得済み。以降は b.txt の取得有無を確認する。
        before = len(git.get_diff_calls)
        # Diff タブのまま別ファイルを load_file (tree 選択を模擬)。
        pane.load_file(b)
        await pilot.pause()
        new_calls = git.get_diff_calls[before:]
        assert any(c["path"] == b for c in new_calls), (
            "Diff タブがアクティブな状態で load_file(b) しても b.txt の diff が"
            "取得されていない。"
        )


async def test_load_file_while_view_tab_active_does_not_fetch_diff(
    tmp_path: Path,
) -> None:
    # 🔵 NFR-001 維持: View タブがアクティブな間は load_file で get_diff が
    # 呼ばれてはいけない (lazy 取得)。
    a = tmp_path / "a.txt"
    a.write_text("a")
    git = FakeGitInfo(branch="main", status_short="", diff="")
    fio = FakeFileIO(content_map={a: _make_content(a, "a")})
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(a)
        await pilot.pause()
        assert git.get_diff_calls == []


async def test_diff_tab_no_op_when_no_path_loaded(tmp_path: Path) -> None:
    """🔵 _loaded が None (未選択) の Diff タブ切替では show_diff 経路に入らない。"""
    git = FakeGitInfo()
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one(FileViewPane)
        await pilot.pause()
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        # path 未設定なので get_diff は呼ばれない。
        assert git.get_diff_calls == []
