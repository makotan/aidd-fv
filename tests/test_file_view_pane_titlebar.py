"""FileViewPane titlebar layout invariants (Plan: view-diff-header-bar).

🔵 Task 001 (Red): 新レイアウト (titlebar 行 + tabs 行) の widget ツリーと
配置 invariant を Pilot ベースの Red ガードとして固める。

期待される widget ツリー:

    FileViewPane(id="view")
    ├── Horizontal(id="file-view-titlebar")            # 高さ 1 行
    │   ├── Static(id="file-view-path")                # cwd 相対パス表示
    │   └── Container(id="history-buttons")            # ◀ ▶ (titlebar の子)
    │       ├── Button(id="history-back")
    │       └── Button(id="history-forward")
    └── TabbedContent(id="tabs")                       # titlebar の **兄弟**
        ├── TabPane(id="view-tab")
        └── TabPane(id="diff-tab")

Task 001 では実装が存在しないため、本ファイルのほとんどのテストは
ImportError or AssertionError で **失敗する想定** (Red)。Task 002〜004 で
段階的に Green に転じる。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from textual.widgets import Button, Static, TabbedContent, Tabs

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


# ---------------------------------------------------------------------------
# テスト用ダブル (test_file_view_pane_history_buttons.py と同形式)


class _FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル。"""

    def __init__(self) -> None:
        self._is_repo = True
        self._branch = "main"
        self._status_short = ""
        self._diff = ""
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


class _FakeFileIO:
    """🔵 FileIOService Protocol を満たすテスト用ダブル。"""

    def __init__(self) -> None:
        self.write_calls: list[tuple[Path, str, str]] = []

    def read_text(self, path: Path) -> FileContent:
        # 🔵 任意のパスに対して空テキストを返す (titlebar 表示は path 由来なので
        # 内容自体は問題にならない)。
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
# 構造的 invariants


async def test_titlebar_exists_with_height_one(tmp_path: Path) -> None:
    """🔵 #file-view-titlebar が存在し、region.height == 1 行。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        titlebar = pane.query_one("#file-view-titlebar")
        assert titlebar.region.height == 1, (
            f"#file-view-titlebar region.height={titlebar.region.height} "
            "expected == 1 (titlebar は 1 行高さ)"
        )


async def test_file_view_path_static_exists_initially_empty(tmp_path: Path) -> None:
    """🔵 #file-view-path Static が存在し、初期テキストは空文字。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        label = pane.query_one("#file-view-path", Static)
        # Static.renderable は str のはず。
        text = str(label.render())
        assert text == "", f"#file-view-path initial text should be '', got {text!r}"


async def test_history_buttons_parent_is_titlebar(tmp_path: Path) -> None:
    """🔵 #history-buttons の親が #file-view-titlebar (titlebar の子になる)。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        history = pane.query_one("#history-buttons")
        parent = history.parent
        assert parent is not None, "#history-buttons must have a parent"
        assert getattr(parent, "id", None) == "file-view-titlebar", (
            f"#history-buttons parent.id should be 'file-view-titlebar', "
            f"got {getattr(parent, 'id', None)!r}"
        )


async def test_tabs_parent_is_file_view_pane(tmp_path: Path) -> None:
    """🔵 #tabs の親は FileViewPane (titlebar の **兄弟**)。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        parent = tabs.parent
        assert parent is pane, f"#tabs parent should be FileViewPane, got {parent!r}"


async def test_tabs_occupies_full_view_width(tmp_path: Path) -> None:
    """🔵 #tabs の region.width が #view 全幅 (border 控除のみ) を占める。

    titlebar が tabs の上行に配置されるため、tabs は履歴ボタン分の控除なしで
    幅全体を取れる。許容差は border 1 セル。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#view")
        tabs = pilot.app.query_one("#tabs", TabbedContent)
        # content_region は border padding を除いた領域。
        view_content_w = view.content_region.width
        assert tabs.region.width >= view_content_w - 1, (
            f"#tabs width ({tabs.region.width}) should occupy view "
            f"content_region width ({view_content_w}) within 1 cell tolerance"
        )


# ---------------------------------------------------------------------------
# titlebar テキスト更新 (load_file / clear / set_cwd)


async def test_titlebar_shows_relative_path_on_load(tmp_path: Path) -> None:
    """🔵 load_file 後、#file-view-path に cwd 相対パス (`foo.txt`) が表示される。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "foo.txt"
        pane.load_file(target)
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        assert text == "foo.txt", (
            f"#file-view-path should be 'foo.txt' after load_file, got {text!r}"
        )


async def test_titlebar_shows_subdir_relative_path(tmp_path: Path) -> None:
    """🔵 サブディレクトリ配下のファイルは相対パス `sub/bar.py` で表示される。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "sub" / "bar.py"
        pane.load_file(target)
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        expected = str(Path("sub/bar.py"))
        assert text == expected, (
            f"#file-view-path should be {expected!r} after load_file, got {text!r}"
        )


async def test_titlebar_clears_on_clear(tmp_path: Path) -> None:
    """🔵 clear() 後、#file-view-path のテキストが空文字に戻る。"""
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "foo.txt"
        pane.load_file(target)
        await pilot.pause()
        pane.clear()
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        assert text == "", f"#file-view-path should be '' after clear, got {text!r}"


async def test_titlebar_recomputes_on_set_cwd(tmp_path: Path) -> None:
    """🔵 set_cwd() で _current_path は不変だが、titlebar は cwd 切替で再計算される。

    cwd を `tmp_path` から `tmp_path / "sub"` に変えると、`tmp_path / "sub" / "bar.py"`
    の相対表示は `"sub/bar.py"` から `"bar.py"` に変わる。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "sub" / "bar.py"
        pane.load_file(target)
        await pilot.pause()
        # cwd を sub に切り替える。
        pane.set_cwd(tmp_path / "sub")
        await pilot.pause()
        # _current_path は変わらない (load_file 由来のまま)。
        assert pane._current_path == target, (
            f"_current_path should be unchanged after set_cwd, got "
            f"{pane._current_path!r}"
        )
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        assert text == "bar.py", (
            f"#file-view-path should be 'bar.py' after set_cwd to sub, got {text!r}"
        )


# ---------------------------------------------------------------------------
# Task 004: 左省略 (truncate_path_left) と on_resize 配線


async def test_titlebar_long_path_is_truncated_with_ellipsis(tmp_path: Path) -> None:
    """🔵 Task 004: 長いパス (cwd 外で絶対パス) を load_file すると
    `#file-view-path` のテキストが `"..."` で始まる左省略形になる。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        # 🔵 cwd 外の十分長い絶対パスを使うことで `_format_relative_path` の
        # 絶対パスフォールバック経路を通し、titlebar の region.width
        # (~80 セル以下) を確実に超える文字列にする。
        target = (
            tmp_path
            / "very"
            / "long"
            / "nested"
            / "directory"
            / "with"
            / "many"
            / "segments"
            / "that_will_definitely_exceed_the_titlebar_width.txt"
        )
        pane.load_file(target)
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        assert text.startswith("..."), (
            f"#file-view-path should start with '...' for long paths, got {text!r}"
        )
        # 末尾 (basename の suffix) が残ること。少なくとも拡張子 `.txt`
        # を含み、基本ファイル名のいくつかの文字が残る。
        assert text.endswith(".txt"), (
            f"truncated text should keep file extension, got {text!r}"
        )
        assert "_width.txt" in text, (
            f"truncated text should keep basename suffix, got {text!r}"
        )


async def test_titlebar_short_path_is_not_truncated(tmp_path: Path) -> None:
    """🔵 Task 004: 短いパス (`tmp_path / "foo.txt"`) は省略されず
    そのまま `"foo.txt"` で表示される。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "foo.txt"
        pane.load_file(target)
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text = str(label.render())
        assert text == "foo.txt", (
            f"#file-view-path should not be truncated for short path, got {text!r}"
        )
        assert not text.startswith("..."), (
            f"short path should not start with ellipsis, got {text!r}"
        )


async def test_titlebar_text_stable_across_resize_calls(tmp_path: Path) -> None:
    """🔵 Task 004: `_update_titlebar_path` を複数回呼んでも
    Static のテキストが安定 (idempotent) で副作用なし。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        target = tmp_path / "foo.txt"
        pane.load_file(target)
        await pilot.pause()
        label = pane.query_one("#file-view-path", Static)
        text_before = str(label.render())
        # 複数回 _update_titlebar_path を呼んでも同一結果。
        pane._update_titlebar_path()
        pane._update_titlebar_path()
        pane._update_titlebar_path()
        await pilot.pause()
        text_after = str(label.render())
        assert text_before == text_after, (
            f"#file-view-path text should be stable across repeated "
            f"_update_titlebar_path calls: before={text_before!r}, "
            f"after={text_after!r}"
        )


# ---------------------------------------------------------------------------
# Y 軸非重複


async def test_history_buttons_above_tabs_header(tmp_path: Path) -> None:
    """🔵 履歴ボタンとタブヘッダ行の Y 座標が異なる (titlebar が tabs の上)。

    titlebar 行が tabs 行の真上にあるため、`history-back.region.y` は
    `tabs_header.region.y` より小さい (=上にある)。
    """
    fio = _FakeFileIO()
    git = _FakeGitInfo()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=fio, git=git)
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        back = pane.query_one("#history-back", Button)
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs_header = tabs.query_one(Tabs)
        assert back.region.y < tabs_header.region.y, (
            f"history-back Y ({back.region.y}) should be ABOVE "
            f"tabs header Y ({tabs_header.region.y}) — titlebar 行 "
            "が tabs 行の上に配置されること"
        )
