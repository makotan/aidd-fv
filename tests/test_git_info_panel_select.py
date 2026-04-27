"""Tests for GitInfoPanel header Select replacement (TASK-003 / FR-01).

🔵 PRD FR-01: GitInfoPanel のヘッダ Static を Select に置換し、
`list_worktrees` の結果を選択肢として表示する。
- main worktree: 🌿 <branch>
- linked & not detached: 🌴 <branch>
- detached HEAD: 🌴 (detached: <sha7>)
- 非 git: Select は display=False、Static に "(not a git repo)"。
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import Select, Static

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.git_info import (
    DETACHED_MARKER,
    WORKTREE_ICON_LINKED,
    WORKTREE_ICON_MAIN,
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


def _select_options_labels(panel: GitInfoPanel) -> list[str]:
    """🔵 Select の選択肢ラベルを文字列で返す。
    allow_blank=True の Select は内部 _options 先頭に
    `("", Select.NULL)` のプレースホルダを持つため、値が str のものだけ拾う。
    """
    select = panel.query_one("#git-header-select", Select)
    labels: list[str] = []
    for prompt, value in select._options:
        if not isinstance(value, str):
            continue
        if isinstance(prompt, Text):
            labels.append(prompt.plain)
        else:
            labels.append(str(prompt))
    return labels


def _select_values(panel: GitInfoPanel) -> list[str]:
    select = panel.query_one("#git-header-select", Select)
    return [value for _prompt, value in select._options if isinstance(value, str)]


def _static_text(panel: GitInfoPanel) -> str:
    static = panel.query_one("#git-header-static", Static)
    r = getattr(static, "_Static__content", None)
    if isinstance(r, Text):
        return r.plain
    return str(r)


# ---------------------------------------------------------------------------
# Tests


async def test_select_lists_all_worktrees(tmp_path: Path, monkeypatch) -> None:
    """🔵 worktree 複数で Select に全件並ぶ (FR-01)。"""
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
            branch="feature",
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
        labels = _select_options_labels(panel)
        assert len(labels) == 2
        assert f"{WORKTREE_ICON_MAIN} main" in labels
        assert f"{WORKTREE_ICON_LINKED} feature" in labels


async def test_select_visible_with_single_worktree(tmp_path: Path, monkeypatch) -> None:
    """🔵 worktree 1 個でも Select は表示される (FR-01)。"""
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
        select = panel.query_one("#git-header-select", Select)
        assert select.display is True
        labels = _select_options_labels(panel)
        assert len(labels) == 1


async def test_select_initial_value_is_current_worktree(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 現在の worktree が Select.value の初期値 (FR-01)。"""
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
            branch="feature",
            is_detached=False,
            is_main=False,
            head="bbbbbbb1234",
        ),
    ]
    _patch_worktrees(monkeypatch, items)
    _patch_worktree_kind(monkeypatch, "linked")
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(branch="feature")
    fio = FakeFileIO()
    app = TuiApp(root_path=linked, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        select = panel.query_one("#git-header-select", Select)
        assert select.value == str(linked.resolve())


async def test_non_git_hides_select_and_shows_static(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 非 git ディレクトリでは Select=display False / Static=(not a git repo)。"""
    _patch_worktrees(monkeypatch, [])
    _patch_worktree_kind(monkeypatch, None)
    _patch_list_changed_files(monkeypatch)
    git = FakeGitInfo(is_repo=False)
    fio = FakeFileIO()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        select = panel.query_one("#git-header-select", Select)
        static = panel.query_one("#git-header-static", Static)
        assert select.display is False
        assert static.display is True
        assert "not a git repo" in _static_text(panel)


async def test_detached_head_label_format(tmp_path: Path, monkeypatch) -> None:
    """🔵 detached HEAD のラベルが `🌴 (detached: <sha7>)` 形式 (FR-01)。"""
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
            branch=DETACHED_MARKER,
            is_detached=True,
            is_main=False,
            head="abcdef1234567",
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
        labels = _select_options_labels(panel)
        # detached の sha7 (7 文字) がラベルに含まれる。
        expected = f"{WORKTREE_ICON_LINKED} (detached: abcdef1)"
        assert expected in labels


async def test_main_and_linked_icon(tmp_path: Path, monkeypatch) -> None:
    """🔵 is_main / linked のアイコンが 🌿 / 🌴 (FR-01)。"""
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
        labels = _select_options_labels(panel)
        # main worktree → WORKTREE_ICON_MAIN (🌿) が prefix。
        main_label = next(label for label in labels if "main" in label)
        assert main_label.startswith(WORKTREE_ICON_MAIN)
        # linked → WORKTREE_ICON_LINKED (🌴) が prefix。
        feat_label = next(label for label in labels if "feat" in label)
        assert feat_label.startswith(WORKTREE_ICON_LINKED)


async def test_select_value_is_resolved_worktree_path(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 Select.set_options に渡す value は str(worktree.path) (FR-01)。"""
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
        values = _select_values(panel)
        assert str(main.resolve()) in values
        assert str(linked.resolve()) in values
