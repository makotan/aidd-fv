"""Task 009: TuiApp worktree 切替の E2E 統合テスト (PRD §7.3)。

🔵 Intent: pilot ベースで Select 操作 → Modal dismiss まで一気通貫する
シナリオ群を集約する。clean / dirty / discard / cancel / save / 不在パス /
パフォーマンス smoke の 7 種をカバーする。

list_worktrees / get_worktree_kind / list_changed_files をモックし、
Select.value を直接書き換えて WorktreeChanged を発火させる。
Modal はキー (`d` / `escape` / `s`) で dismiss し、後続の reactive 反映を
`pilot.pause()` で待つ。
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.worktree_switch_confirm import (
    WorktreeSwitchConfirmDialog,
)
from aidd_fv.services.git_info import (
    DiffScope,
    GitStatus,
    Worktree,
)

pytestmark = pytest.mark.xdist_group("textual_tui_app_h")


class _FakeGitInfo:
    """🔵 E2E 用 GitInfoService ダブル。実 git コマンドを呼ばずに
    refresh_status / FileViewPane が動くように最低限のメソッドを返す。"""

    def __init__(self, branch: str = "main") -> None:
        self._branch = branch

    def is_git_repo(self, cwd: Path) -> bool:
        return True

    def get_branch(self, cwd: Path) -> str:
        return self._branch

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(self, cwd: Path, path: Path, *, scope: DiffScope = "unstaged") -> str:
        return ""

    def get_status(self, cwd: Path) -> GitStatus:
        return GitStatus(branch=self._branch, status_short="")


def _make_worktree(path: Path, branch: str, *, is_main: bool = False) -> Worktree:
    """🔵 Intent: テスト用 Worktree 生成ヘルパ。path は resolve 済みで返す。"""
    return Worktree(
        path=path.resolve(),
        branch=branch,
        is_detached=False,
        is_main=is_main,
        head="0" * 40,
    )


def _patch_panel_helpers(
    monkeypatch: pytest.MonkeyPatch, worktrees: list[Worktree]
) -> None:
    """🔵 GitInfoPanel が refresh_status で参照する 3 関数をモックする。"""
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_worktrees",
        lambda cwd: worktrees,
    )
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.list_changed_files",
        lambda cwd, root: [],
    )
    monkeypatch.setattr(
        "aidd_fv.commands.widgets.git_info_panel.get_worktree_kind",
        lambda cwd: "main",
    )


async def test_e2e_clean_switch_updates_root_tree_and_panel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=False で Select 変更 → root / Tree / GitInfoPanel が new_path に
    更新され、ConfirmDialog は積まれない (PRD §7.3 clean シナリオ)。"""
    other = tmp_path / "other"
    other.mkdir()
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    async with app.run_test() as pilot:
        await pilot.pause()
        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        # 🔵 dirty なファイルは無いので即時切替経路に乗る。
        select.value = str(other.resolve())
        # Modal push / Saved 等の async 経路を吸収するため複数回 pause。
        for _ in range(4):
            await pilot.pause()

        assert app.root_path == other.resolve()
        tree = pilot.app.query_one(_ExplorerTree)
        assert Path(tree.path) == other.resolve()
        panel = pilot.app.query_one(GitInfoPanel)
        assert panel._cwd == other.resolve()
        assert app.current_path is None
        # 🔵 ConfirmDialog は積まれない (default screen のみ)。
        screen_stack = pilot.app.screen_stack
        assert not any(isinstance(s, WorktreeSwitchConfirmDialog) for s in screen_stack)


async def test_e2e_dirty_switch_pushes_confirm_dialog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=True で Select 変更 → WorktreeSwitchConfirmDialog が
    screen_stack のトップに積まれる。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("hello")
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True
        await pilot.pause()

        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        select.value = str(other.resolve())
        for _ in range(4):
            await pilot.pause()

        # 🔵 確認ダイアログがトップに来ている。
        assert isinstance(pilot.app.screen, WorktreeSwitchConfirmDialog)
        # 🔵 root はまだ切替前。
        assert app.root_path == tmp_path


async def test_e2e_dirty_discard_proceeds_with_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 ConfirmDialog で `d` → root が new_path に切替、ファイル変更は破棄。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("hello")
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)
    write_calls: list[tuple[Path, str, str]] = []

    # 🔵 FileIO は実 I/O。書込みが起きていないことを確認したいので write_text
    # を観測スタブ化する (デフォルト _DefaultFileIO を使い、write_text のみ差替)。
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)

        def fake_write(path: Path, content: str, newline: str) -> None:
            write_calls.append((path, content, newline))

        monkeypatch.setattr(pane._fio, "write_text", fake_write)

        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True
        await pilot.pause()

        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        select.value = str(other.resolve())
        for _ in range(4):
            await pilot.pause()
        assert isinstance(pilot.app.screen, WorktreeSwitchConfirmDialog)

        # 🔵 d キーで discard → Modal dismiss → _apply_worktree_switch。
        await pilot.press("d")
        for _ in range(6):
            await pilot.pause()

        assert app.root_path == other.resolve()
        # 🔵 破棄経路なので write_text は呼ばれていない。
        assert write_calls == []


async def test_e2e_dirty_cancel_rolls_back_select(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 ConfirmDialog で `Esc` → root 不変 / Select.value が old_path に戻る /
    二重 WorktreeChanged が発火しない。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("hello")
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    apply_calls: list[Path] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True
        await pilot.pause()

        # 🔵 _apply_worktree_switch の呼び出し回数を観測 (rollback で 0 回のまま)。
        monkeypatch.setattr(
            app, "_apply_worktree_switch", lambda p: apply_calls.append(p)
        )

        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        select.value = str(other.resolve())
        for _ in range(4):
            await pilot.pause()
        assert isinstance(pilot.app.screen, WorktreeSwitchConfirmDialog)

        await pilot.press("escape")
        for _ in range(6):
            await pilot.pause()

        # 🔵 cancel 経由なので _apply_worktree_switch は一度も呼ばれない。
        assert apply_calls == []
        assert app.root_path == tmp_path
        # 🔵 rollback 後の Select.value は old_path (=tmp_path)。
        assert select.value == str(tmp_path.resolve())
        # 🔵 二重 Changed 防止の確証として、現在の screen が default screen に
        # 戻っており Modal が積まれていないことを検証する。
        assert not isinstance(pilot.app.screen, WorktreeSwitchConfirmDialog)


async def test_e2e_dirty_save_persists_then_switches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 ConfirmDialog で `s` → save → ファイル保存 → root が new_path に切替。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("hello")
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)
    write_calls: list[tuple[Path, str, str]] = []

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)

        def fake_write(path: Path, content: str, newline: str) -> None:
            write_calls.append((path, content, newline))

        monkeypatch.setattr(pane._fio, "write_text", fake_write)

        pane.load_file(target)
        await pilot.pause()
        # 🔵 編集を入れて dirty に遷移させる。
        from aidd_fv.commands.widgets.annotated_text_area import AnnotatedTextArea

        text_area = pane.query_one("#text-area", AnnotatedTextArea)
        text_area.text = "hello edited"
        await pilot.pause()
        assert pane.dirty is True

        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        select.value = str(other.resolve())
        for _ in range(4):
            await pilot.pause()
        assert isinstance(pilot.app.screen, WorktreeSwitchConfirmDialog)

        # 🔵 _apply_worktree_switch 呼び出しを観測。本テストでは Saved 経由で
        # _apply_worktree_switch(other) が呼ばれることまでを E2E で担保する。
        # 実体の root_path 切替後にさらに refresh_status 副作用で別 Changed が
        # 流れる可能性があるが、それは別シナリオの責務として観測のみに留める。
        apply_calls: list[Path] = []

        def observe_apply(p: Path) -> None:
            apply_calls.append(p)
            # 🟡 副作用を呼ばず、root_path のみ更新して E2E の検証点を残す。
            app.root_path = p

        monkeypatch.setattr(app, "_apply_worktree_switch", observe_apply)

        await pilot.press("s")
        # 🔵 Modal dismiss → callback → save() → Saved Message → 後続の
        # on_file_view_pane_saved が動くまで多めに pause を回す。
        for _ in range(8):
            await pilot.pause()

        # 🔵 save → write_text が呼ばれて Saved Message → _apply_worktree_switch。
        assert len(write_calls) == 1, f"write_calls={write_calls!r}"
        assert write_calls[0][0] == target
        # 🔵 最初の apply 呼び出しは other.resolve() であること。
        assert apply_calls and apply_calls[0] == other.resolve(), (
            f"apply_calls={apply_calls!r}"
        )
        assert app.root_path == other.resolve()
        assert app._pending_switch_path is None


async def test_e2e_switch_to_missing_path_notifies_and_rolls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 切替先 worktree path を消してから切替試行 → notify_error +
    Select.value が old_path にロールバック / root 不変。"""
    other = tmp_path / "other"
    other.mkdir()
    worktrees = [
        _make_worktree(tmp_path, "main", is_main=True),
        _make_worktree(other, "feature"),
    ]
    _patch_panel_helpers(monkeypatch, worktrees)

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    err_calls: list[str] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        monkeypatch.setattr(app, "_notify_error", lambda msg: err_calls.append(msg))

        # 🔵 Select は `other` を持ったまま、実体ディレクトリだけ消す。
        import shutil

        shutil.rmtree(other)

        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        select.value = str(other.resolve())
        for _ in range(4):
            await pilot.pause()

        # 🔵 _notify_error が 1 回呼ばれ、root は変わらない。
        assert len(err_calls) == 1
        assert app.root_path == tmp_path
        # 🔵 rollback により Select.value は old_path (=tmp_path) に戻る。
        assert select.value == str(tmp_path.resolve())


async def test_e2e_refresh_status_with_ten_worktrees_under_100ms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 任意・smoke: worktree 10 個で refresh_status の 100ms 以下を確認。"""
    worktrees = [_make_worktree(tmp_path, "main", is_main=True)]
    for i in range(9):
        wt = tmp_path / f"wt{i}"
        wt.mkdir()
        worktrees.append(_make_worktree(wt, f"feature-{i}"))
    _patch_panel_helpers(monkeypatch, worktrees)

    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, git=_FakeGitInfo())
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        # 🔵 1 回の refresh_status 所要時間を計測 (subprocess なし)。
        start = time.perf_counter()
        panel.refresh_status()
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert elapsed_ms < 100, f"refresh_status too slow: {elapsed_ms:.1f}ms"
