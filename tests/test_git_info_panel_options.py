"""TASK-004 — Vertical(Static, OptionList) 化された GitInfoPanel の追加テスト。

worktree アイコン併記ヘッダ、更新ファイル一覧描画、FileChosen Message 発火、
OptionList の clear/再追加、長パス描画の安全性を検証する。
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import OptionList, Select, Static

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.git_info import ChangedFile, NotAGitRepoError, Worktree


class _FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル (最小実装)。"""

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
        return ""

    def get_diff(self, cwd: Path, path: Path, *, scope=None) -> str:  # noqa: ARG002
        return ""

    def get_status(self, cwd: Path):  # noqa: ANN201
        from aidd_fv.services.git_info import GitStatus

        if not self._is_repo:
            raise NotAGitRepoError(str(cwd))
        return GitStatus(branch=self._branch, status_short="")


class _FakeFileIO:
    def read_text(self, path: Path):  # noqa: ANN201
        from aidd_fv.services.file_io import FileContent

        return FileContent(
            path=path, content="", newline="\n", size=0, language_hint=None
        )

    def write_text(self, path: Path, content: str, newline: str) -> None:
        return None

    def launch_editor(self, path: Path) -> int:
        return 0


def _header_text(panel: GitInfoPanel) -> str:
    """🔵 TASK-003 後: 非 git 時は Static の文字列、git 時は Select の選択中
    label を返すヘルパ。テストの呼び出し側に合わせて切り替える。"""
    static = panel.query_one("#git-header-static", Static)
    if static.display:
        r = getattr(static, "_Static__content", None)
        return r.plain if isinstance(r, Text) else str(r)
    select = panel.query_one("#git-header-select", Select)
    for prompt, value in select._options:
        if isinstance(value, str) and value == select.value:
            return prompt.plain if isinstance(prompt, Text) else str(prompt)
    # Select に該当値がない場合 (allow_blank): 空文字。
    return ""


def _patch_worktrees(monkeypatch, items: list[Worktree]) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_worktrees",
        lambda cwd: items,
    )


def _option_labels(panel: GitInfoPanel) -> list[str]:
    option_list = panel.query_one("#git-list", OptionList)
    labels: list[str] = []
    for i in range(option_list.option_count):
        opt = option_list.get_option_at_index(i)
        prompt = opt.prompt
        labels.append(prompt.plain if isinstance(prompt, Text) else str(prompt))
    return labels


def _patch_worktree_kind(monkeypatch, kind: str | None) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: kind,
    )


def _patch_list_changed_files(monkeypatch, files: list[ChangedFile]) -> None:
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: files,
    )


def _make_app(tmp_path: Path, git) -> TuiApp:
    return TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=_FakeFileIO(),
        git=git,
    )


# ---------------------------------------------------------------------------
# header icon tests


async def test_main_worktree_icon(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-09 / FR-01: main worktree で Select の選択中ラベルが
    `🌿 <branch>` になる。"""
    _patch_worktree_kind(monkeypatch, "main")
    _patch_list_changed_files(monkeypatch, [])
    _patch_worktrees(
        monkeypatch,
        [
            Worktree(
                path=tmp_path.resolve(),
                branch="trunk",
                is_detached=False,
                is_main=True,
                head="aaaaaaa",
            )
        ],
    )
    app = _make_app(tmp_path, _FakeGitInfo(branch="trunk"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        assert _header_text(panel).strip() == "\U0001f33f trunk"


async def test_linked_worktree_icon(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-09 / FR-01: linked worktree で Select の選択中ラベルが
    `🌴 <branch>` になる。"""
    _patch_worktree_kind(monkeypatch, "linked")
    _patch_list_changed_files(monkeypatch, [])
    _patch_worktrees(
        monkeypatch,
        [
            Worktree(
                path=tmp_path.resolve(),
                branch="feature/x",
                is_detached=False,
                is_main=False,
                head="bbbbbbb",
            )
        ],
    )
    app = _make_app(tmp_path, _FakeGitInfo(branch="feature/x"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        assert _header_text(panel).strip() == "\U0001f334 feature/x"


# ---------------------------------------------------------------------------
# OptionList content tests


async def test_changed_files_render_in_option_list(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-04: list_changed_files の結果が OptionList に整形される。"""
    _patch_worktree_kind(monkeypatch, "main")
    files = [
        ChangedFile(
            abs_path=tmp_path / "a.txt",
            rel_path="a.txt",
            code="modified",
            symbol="M ",
        ),
        ChangedFile(
            abs_path=tmp_path / "sub" / "b.py",
            rel_path="sub/b.py",
            code="untracked",
            symbol="??",
        ),
        ChangedFile(
            abs_path=tmp_path / "c.md",
            rel_path="c.md",
            code="staged",
            symbol="A ",
        ),
    ]
    _patch_list_changed_files(monkeypatch, files)
    app = _make_app(tmp_path, _FakeGitInfo(branch="feature/x"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        labels = _option_labels(panel)
        assert len(labels) == 3
        assert "M  a.txt" in labels
        assert "?? b.py\n   sub" in labels
        assert "A  c.md" in labels


async def test_refresh_clears_and_repopulates(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-04: refresh_status() で OptionList が clear → 再追加される。"""
    _patch_worktree_kind(monkeypatch, "main")
    state: dict[str, list[ChangedFile]] = {
        "files": [
            ChangedFile(
                abs_path=tmp_path / "a.txt",
                rel_path="a.txt",
                code="modified",
                symbol="M ",
            ),
            ChangedFile(
                abs_path=tmp_path / "b.txt",
                rel_path="b.txt",
                code="modified",
                symbol="M ",
            ),
        ]
    }
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: state["files"],
    )
    app = _make_app(tmp_path, _FakeGitInfo(branch="main"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        option_list = panel.query_one("#git-list", OptionList)
        assert option_list.option_count == 2
        state["files"] = [
            ChangedFile(
                abs_path=tmp_path / "c.txt",
                rel_path="c.txt",
                code="untracked",
                symbol="??",
            ),
        ]
        panel.refresh_status()
        await pilot.pause()
        assert option_list.option_count == 1
        assert _option_labels(panel) == ["?? c.txt"]


async def test_deep_path_renders_two_line_label(tmp_path: Path, monkeypatch) -> None:
    """🔵 PRD §5.3: 深い階層の rel_path は 2 行ラベル `M  basename\\n   parent` で
    OptionList に渡る (format_changed_file_label 経由)。"""
    _patch_worktree_kind(monkeypatch, "main")
    files = [
        ChangedFile(
            abs_path=tmp_path / "src" / "pkg" / "mod" / "basename.py",
            rel_path="src/pkg/mod/basename.py",
            code="modified",
            symbol="M ",
        ),
    ]
    _patch_list_changed_files(monkeypatch, files)
    app = _make_app(tmp_path, _FakeGitInfo(branch="main"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        option_list = panel.query_one("#git-list", OptionList)
        prompt = option_list.get_option_at_index(0).prompt
        assert isinstance(prompt, Text)
        assert prompt.plain == "M  basename.py\n   src/pkg/mod"


async def test_long_path_renders_without_error(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-05: 200 文字級のパスでも例外を出さず描画する。"""
    _patch_worktree_kind(monkeypatch, "main")
    long_rel = "a/" * 99 + "x.txt"
    files = [
        ChangedFile(
            abs_path=tmp_path / long_rel,
            rel_path=long_rel,
            code="modified",
            symbol="M ",
        ),
    ]
    _patch_list_changed_files(monkeypatch, files)
    app = _make_app(tmp_path, _FakeGitInfo(branch="main"))
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()
        option_list = panel.query_one("#git-list", OptionList)
        assert option_list.option_count == 1


# ---------------------------------------------------------------------------
# FileChosen Message tests


async def test_file_chosen_message_on_enter(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-06: OptionList 行で Enter → FileChosen が post される。"""
    _patch_worktree_kind(monkeypatch, "main")
    abs_path = tmp_path / "a.txt"
    _patch_list_changed_files(
        monkeypatch,
        [
            ChangedFile(
                abs_path=abs_path,
                rel_path="a.txt",
                code="modified",
                symbol="M ",
            )
        ],
    )
    app = _make_app(tmp_path, _FakeGitInfo(branch="main"))

    received: list[Path] = []
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()

        original = panel.post_message

        def capture(msg):  # type: ignore[no-untyped-def]
            if isinstance(msg, GitInfoPanel.FileChosen):
                received.append(msg.path)
            return original(msg)

        panel.post_message = capture  # type: ignore[assignment]

        option_list = panel.query_one("#git-list", OptionList)
        option_list.focus()
        option_list.highlighted = 0
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert received == [abs_path]


async def test_file_chosen_message_on_click(tmp_path: Path, monkeypatch) -> None:
    """🔵 FR-06: OptionList 行をクリック → FileChosen が post される。"""
    _patch_worktree_kind(monkeypatch, "main")
    abs_path = tmp_path / "a.txt"
    _patch_list_changed_files(
        monkeypatch,
        [
            ChangedFile(
                abs_path=abs_path,
                rel_path="a.txt",
                code="modified",
                symbol="M ",
            )
        ],
    )
    app = _make_app(tmp_path, _FakeGitInfo(branch="main"))

    received: list[Path] = []
    async with app.run_test() as pilot:
        panel = pilot.app.query_one(GitInfoPanel)
        await pilot.pause()

        original = panel.post_message

        def capture(msg):  # type: ignore[no-untyped-def]
            if isinstance(msg, GitInfoPanel.FileChosen):
                received.append(msg.path)
            return original(msg)

        panel.post_message = capture  # type: ignore[assignment]

        option_list = panel.query_one("#git-list", OptionList)
        option_list.focus()
        option_list.highlighted = 0
        await pilot.pause()
        # 🔵 offset (col, row) で option 行内のセルを指定する。
        await pilot.click("#git-list", offset=(2, 1))
        await pilot.pause()
        assert received == [abs_path]
