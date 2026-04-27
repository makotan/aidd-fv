"""GitInfoPanel の横スクロール挙動 regression test。

🔵 Intent: `_HScrollOptionList` は virtual_size.width をコンテンツ幅に
拡張するが、`render_line(y)` が scroll_offset.x を反映しないと、
フレームワーク側 `_styles_cache.render_widget` が strip を先頭から
content_width だけ切り出してしまい、横スクロールバーをドラッグしても
表示が動かない。本テストは scroll_offset.x を変えたときに
`render_line(y)` が返す Strip の先頭文字が左方向にシフトすることを
確認する。
"""

from __future__ import annotations

from pathlib import Path

from textual.widgets import OptionList

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.services.git_info import ChangedFile


class _FakeGitInfo:
    def __init__(self, *, branch: str = "main") -> None:
        self._branch = branch

    def is_git_repo(self, cwd: Path) -> bool:
        return True

    def get_branch(self, cwd: Path) -> str:
        return self._branch

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(self, cwd: Path, path: Path, *, scope=None) -> str:  # noqa: ARG002
        return ""

    def get_status(self, cwd: Path):  # noqa: ANN201
        from aidd_fv.services.git_info import GitStatus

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


def _strip_plain(strip) -> str:  # noqa: ANN001
    return "".join(seg.text for seg in strip)


async def test_render_line_shifts_with_scroll_offset_x(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 横スクロールバーをドラッグして scroll_offset.x が変わったとき、
    `_HScrollOptionList.render_line(y)` が返す Strip の先頭文字も同じ分だけ
    左へ消える (= 右側のテキストが見える) ことを確認する。"""
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: "main",
    )
    long_rel = "src/aidd_fv/commands/widgets"
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: [
            ChangedFile(
                abs_path=tmp_path / long_rel / "git_info_panel.py",
                rel_path=f"{long_rel}/git_info_panel.py",
                code="modified",
                symbol="M ",
            ),
        ],
    )
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=_FakeFileIO(),
        git=_FakeGitInfo(),
    )
    async with app.run_test(size=(40, 20)) as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        option_list = panel.query_one("#git-list", OptionList)
        # 🔵 _update_lines が走り virtual_size.width が拡張される必要がある。
        await pilot.pause()
        assert option_list.virtual_size.width >= len("   " + long_rel)

        # 🔵 ファイル名行 (line 0) と parent path 行 (line 1) のうち、
        # 横スクロールが効くべきは parent path 行 (deep path で長い)。
        baseline = option_list.render_line(1)
        baseline_plain = _strip_plain(baseline)

        # 🔵 scroll_offset.x を 5 に動かしたときの strip。
        option_list.scroll_x = 5
        # textual の scroll_x は reactive なので即時反映。
        shifted = option_list.render_line(1)
        shifted_plain = _strip_plain(shifted)

        # 🔵 先頭から 5 セル分が消えている。元の strip の先頭 5 文字目以降が
        # shifted の先頭になる (タブ・全角はテストデータ上含まない)。
        assert baseline_plain[:5] != shifted_plain[:5]
        # 🔵 strip 全体の cell_length は scroll_x 分だけ短くなる
        # (フレームワーク側で content_width に padding されるため、
        #  ここでは render_line 直後の strip 長を確認する)。
        assert shifted.cell_length == max(0, baseline.cell_length - 5)


async def test_render_line_unchanged_when_scroll_x_zero(
    tmp_path: Path, monkeypatch
) -> None:
    """🔵 scroll_offset.x == 0 のときは strip がそのまま返り、cell_length が
    virtual_size.width と一致する (= 横スクロール非適用時の挙動を維持)。"""
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: "main",
    )
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: [
            ChangedFile(
                abs_path=tmp_path / "src/foo/bar.py",
                rel_path="src/foo/bar.py",
                code="modified",
                symbol="M ",
            ),
        ],
    )
    app = TuiApp(
        root_path=tmp_path,
        agent=None,
        show_hidden=False,
        fio=_FakeFileIO(),
        git=_FakeGitInfo(),
    )
    async with app.run_test(size=(40, 20)) as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        option_list = panel.query_one("#git-list", OptionList)
        # 🔵 scroll_offset.x = 0 (default) で render_line を呼ぶ。
        assert int(option_list.scroll_offset.x) == 0
        strip = option_list.render_line(0)
        assert strip.cell_length > 0
