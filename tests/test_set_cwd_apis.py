"""Task 005: 子ウィジェットの set_cwd / set_root / clear API テスト (FR-07)。

🔵 Intent: TuiApp が private 属性に直接触らずに子ウィジェットの cwd を切替
できることを保証する単体テスト群。
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.widgets import TextArea

from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError


# ---------------------------------------------------------------------------
# 共通テストダブル


class FakeFileIO:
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


class FakeGitInfo:
    def __init__(self, *, is_repo: bool = True, branch: str = "main") -> None:
        self._is_repo = is_repo
        self._branch = branch

    def is_git_repo(self, cwd: Path) -> bool:
        return self._is_repo

    def get_branch(self, cwd: Path) -> str:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return self._branch

    def get_status_short(self, cwd: Path) -> str:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return ""

    def get_diff(self, cwd: Path, path: Path, *, scope: DiffScope = "unstaged") -> str:
        del scope
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return ""

    def get_status(self, cwd: Path) -> GitStatus:
        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return GitStatus(branch=self._branch, status_short="")


def _make_content(path: Path, text: str) -> FileContent:
    return FileContent(
        path=path,
        content=text,
        newline="\n",
        size=len(text.encode("utf-8")),
        language_hint=None,
    )


# ---------------------------------------------------------------------------
# _ExplorerTree.set_root


class _TreeOnlyApp(App):
    def __init__(self, root: Path) -> None:
        super().__init__()
        self._root = root

    def compose(self) -> ComposeResult:
        yield _ExplorerTree(str(self._root), show_hidden=False, id="tree")


async def test_explorer_tree_set_root_updates_state(tmp_path: Path) -> None:
    """🔵 set_root で path / _root_resolved / _status_map が更新される。"""
    other = tmp_path / "other"
    other.mkdir()
    (other / "x.txt").write_text("x")
    app = _TreeOnlyApp(tmp_path)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        # 事前に dirty な状態を作る
        tree._status_map = {tmp_path / "dummy": "modified"}  # type: ignore[dict-item]
        tree._dirty_dirs = {tmp_path / "dummy"}

        tree.set_root(other)
        await pilot.pause()

        # DirectoryTree は path を Path 化して保持するため、Path 比較する。
        assert Path(tree.path) == other
        assert tree._root_resolved == other.resolve()
        assert tree._status_map == {}
        assert tree._dirty_dirs == set()


async def test_explorer_tree_set_root_reloads_children(tmp_path: Path) -> None:
    """🔵 set_root 後 reload が起動し、新 root 配下のエントリが取り出せる。"""
    a = tmp_path / "a"
    a.mkdir()
    (a / "alpha.txt").write_text("a")
    b = tmp_path / "b"
    b.mkdir()
    (b / "bravo.txt").write_text("b")

    app = _TreeOnlyApp(a)
    async with app.run_test() as pilot:
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        await pilot.pause()

        tree.set_root(b)
        # reload 後の DirectoryTree 子ノードロードを待つ。
        for _ in range(8):
            await pilot.pause()

        # root の DirEntry が b を指していること。
        assert tree.root.data is not None
        root_entry_path = Path(tree.root.data.path).resolve()
        assert root_entry_path == b.resolve()


# ---------------------------------------------------------------------------
# FileViewPane.set_cwd / clear


class _PaneOnlyApp(App):
    def __init__(self, *, fio: FakeFileIO, git: FakeGitInfo, cwd: Path) -> None:
        super().__init__()
        self._fio = fio
        self._git = git
        self._cwd = cwd

    def compose(self) -> ComposeResult:
        yield FileViewPane(fio=self._fio, git=self._git, cwd=self._cwd, id="view")


async def test_file_view_pane_set_cwd_updates_self_and_diff(tmp_path: Path) -> None:
    """🔵 set_cwd で _cwd と DiffView._cwd が同時に更新される。"""
    other = tmp_path / "other"
    other.mkdir()
    fio = FakeFileIO()
    git = FakeGitInfo()
    app = _PaneOnlyApp(fio=fio, git=git, cwd=tmp_path)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one("#view", FileViewPane)
        await pilot.pause()
        diff_view = pane.query_one("#diff-view", DiffView)
        assert pane._cwd == tmp_path
        assert diff_view._cwd == tmp_path

        pane.set_cwd(other)
        await pilot.pause()

        assert pane._cwd == other
        assert diff_view._cwd == other


async def test_file_view_pane_clear_resets_state(tmp_path: Path) -> None:
    """🔵 clear で text/loaded/current_path/dirty/changed_lines が初期化される。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    git = FakeGitInfo()
    app = _PaneOnlyApp(fio=fio, git=git, cwd=tmp_path)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one("#view", FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        ta = pane.query_one("#text-area", TextArea)
        # 編集して dirty を立てる
        ta.text = "edited"
        await pilot.pause()
        assert pane.dirty is True
        assert pane._current_path == target

        # 強制的に changed_lines に値を入れて clear で空になることを確認
        annotated = pane.query_one("#text-area", AnnotatedTextArea)
        annotated.changed_lines = {1: "modified"}

        pane.clear()
        await pilot.pause()

        assert pane._current_path is None
        assert pane._loaded is None
        assert pane.dirty is False
        assert ta.text == ""
        assert annotated.changed_lines == {}


async def test_file_view_pane_clear_does_not_mark_dirty(tmp_path: Path) -> None:
    """🔵 clear 時の text="" 代入で on_text_area_changed が dirty を立てないこと。"""
    target = tmp_path / "a.txt"
    target.write_text("hello")
    fio = FakeFileIO(content_map={target: _make_content(target, "hello")})
    git = FakeGitInfo()
    app = _PaneOnlyApp(fio=fio, git=git, cwd=tmp_path)
    async with app.run_test() as pilot:
        pane = pilot.app.query_one("#view", FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.clear()
        # suppress カウンタ消化のため複数回 pause を回す。
        for _ in range(4):
            await pilot.pause()
        assert pane.dirty is False


# ---------------------------------------------------------------------------
# GitInfoPanel.set_cwd


class _PanelOnlyApp(App):
    def __init__(self, *, git: FakeGitInfo, cwd: Path) -> None:
        super().__init__()
        self._git = git
        self._cwd = cwd

    def compose(self) -> ComposeResult:
        yield GitInfoPanel(git=self._git, cwd=self._cwd, id="git-panel")


async def test_git_info_panel_set_cwd_updates_cwd_only(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 set_cwd で _cwd が更新され、refresh_status は呼ばれない。"""
    other = tmp_path / "other"
    other.mkdir()

    # 監視用カウンタ
    refresh_calls: list[int] = []

    git = FakeGitInfo()
    app = _PanelOnlyApp(git=git, cwd=tmp_path)

    # list_changed_files / get_worktree_kind を no-op patch
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: "main",
    )
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: [],
    )

    async with app.run_test() as pilot:
        panel = pilot.app.query_one("#git-panel", GitInfoPanel)
        await pilot.pause()
        assert panel._cwd == tmp_path

        # set_cwd 呼び出し直前の refresh_status を spy 化。
        orig_refresh = panel.refresh_status

        def spy_refresh() -> None:
            refresh_calls.append(1)
            orig_refresh()

        panel.refresh_status = spy_refresh  # type: ignore[method-assign]

        panel.set_cwd(other)
        await pilot.pause()

        assert panel._cwd == other
        assert refresh_calls == []


# ---------------------------------------------------------------------------
# DiffView.set_cwd


class _DiffOnlyApp(App):
    def __init__(self, *, git: FakeGitInfo, cwd: Path) -> None:
        super().__init__()
        self._git = git
        self._cwd = cwd

    def compose(self) -> ComposeResult:
        yield DiffView(git=self._git, cwd=self._cwd, id="diff")


async def test_diff_view_set_cwd_updates_cwd(tmp_path: Path) -> None:
    """🔵 DiffView.set_cwd で _cwd が更新される。"""
    other = tmp_path / "other"
    other.mkdir()
    git = FakeGitInfo()
    app = _DiffOnlyApp(git=git, cwd=tmp_path)
    async with app.run_test() as pilot:
        dv = pilot.app.query_one("#diff", DiffView)
        await pilot.pause()
        assert dv._cwd == tmp_path
        dv.set_cwd(other)
        await pilot.pause()
        assert dv._cwd == other
