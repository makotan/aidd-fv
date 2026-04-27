"""Task 006/008: TuiApp._apply_worktree_switch (PRD FR-05) 単体テスト群。

🔵 Intent: worktree 切替時に root 差し替え + 子ウィジェット再ロード +
current_path リセット + Tree フォーカス復帰が一括で行われることを保証する。

タスク008: `on_git_info_panel_worktree_changed` の dirty 分岐 / 確認ダイアログ /
ロールバック / save 連鎖の単体検証も同ファイルに集約する。

タスク009 の pilot ベース E2E シナリオは
`tests/test_tui_app_worktree_switch_e2e.py` に分離している (500 行ルール対応)。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.worktree_switch_confirm import (
    WorktreeSwitchConfirmDialog,
)

pytestmark = pytest.mark.xdist_group("textual_tui_app_g")


async def test_apply_worktree_switch_updates_root_path(tmp_path: Path) -> None:
    """🔵 _apply_worktree_switch 後 app.root_path が new_path に切り替わる。"""
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        app._apply_worktree_switch(other)
        await pilot.pause()
        assert app.root_path == other


async def test_apply_worktree_switch_swaps_explorer_tree_root(tmp_path: Path) -> None:
    """🔵 _ExplorerTree.path が new_path 文字列に切替されること。"""
    other = tmp_path / "other"
    other.mkdir()
    (other / "x.txt").write_text("x")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        app._apply_worktree_switch(other)
        # reload 後の DirectoryTree 子ノードロードを待つ。
        for _ in range(8):
            await pilot.pause()
        tree = pilot.app.query_one(_ExplorerTree)
        assert Path(tree.path) == other


async def test_apply_worktree_switch_resets_file_view_pane(tmp_path: Path) -> None:
    """🔵 FileViewPane._cwd 更新 & _current_path が None にクリアされる。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "hello.txt"
    target.write_text("hello")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        # 事前にファイルを開いた状態にする
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        assert pane._current_path == target

        app._apply_worktree_switch(other)
        await pilot.pause()

        assert pane._cwd == other
        assert pane._current_path is None


async def test_apply_worktree_switch_updates_git_info_panel_cwd(tmp_path: Path) -> None:
    """🔵 GitInfoPanel._cwd が new_path に更新される。"""
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        assert panel._cwd == tmp_path

        app._apply_worktree_switch(other)
        await pilot.pause()

        assert panel._cwd == other


async def test_apply_worktree_switch_clears_current_path(tmp_path: Path) -> None:
    """🔵 reactive current_path が None にリセットされる。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "hello.txt"
    target.write_text("hello")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        app.current_path = target
        await pilot.pause()
        assert app.current_path == target

        app._apply_worktree_switch(other)
        await pilot.pause()

        assert app.current_path is None


async def test_apply_worktree_switch_focuses_explorer_tree(tmp_path: Path) -> None:
    """🔵 切替後フォーカスが _ExplorerTree に戻ること。"""
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test() as pilot:
        await pilot.pause()
        # 別の widget にフォーカスを移しておく
        panel = pilot.app.query_one(GitInfoPanel)
        panel.focus()
        await pilot.pause()

        app._apply_worktree_switch(other)
        await pilot.pause()

        assert isinstance(app.focused, _ExplorerTree)


# --- Task 008: on_git_info_panel_worktree_changed の単体テスト ---


def _make_event(new_path: Path, old_path: Path) -> GitInfoPanel.WorktreeChanged:
    """🔵 Intent: WorktreeChanged Message のテスト用ヘルパ。"""
    return GitInfoPanel.WorktreeChanged(new_path=new_path, old_path=old_path)


async def test_on_worktree_changed_dirty_false_applies_immediately(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=False のとき確認なしで _apply_worktree_switch が呼ばれる。"""
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    calls: list[Path] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.dirty = False
        monkeypatch.setattr(app, "_apply_worktree_switch", lambda p: calls.append(p))
        app.on_git_info_panel_worktree_changed(_make_event(other, tmp_path))
        await pilot.pause()
        assert calls == [other]


async def test_on_worktree_changed_dirty_discard_applies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=True で discard 選択時 _apply_worktree_switch が呼ばれる。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("a")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    calls: list[Path] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True
        monkeypatch.setattr(app, "_apply_worktree_switch", lambda p: calls.append(p))

        # 🟡 push_screen を skip し、コールバックを直接呼ぶ stub。
        captured: dict[str, object] = {}

        def fake_push_screen(screen, callback):  # type: ignore[no-untyped-def]
            captured["screen"] = screen
            captured["callback"] = callback

        monkeypatch.setattr(app, "push_screen", fake_push_screen)
        app.on_git_info_panel_worktree_changed(_make_event(other, tmp_path))
        await pilot.pause()

        assert isinstance(captured["screen"], WorktreeSwitchConfirmDialog)
        # 🔵 discard を選んだ体でコールバックを発火。
        captured["callback"]("discard")  # type: ignore[operator]
        await pilot.pause()
        assert calls == [other]


async def test_on_worktree_changed_dirty_cancel_rolls_back_select(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=True で cancel を選ぶと Select が old_path に戻り、root_path 不変。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("a")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    apply_calls: list[Path] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True
        monkeypatch.setattr(
            app, "_apply_worktree_switch", lambda p: apply_calls.append(p)
        )

        captured: dict[str, object] = {}

        def fake_push_screen(screen, callback):  # type: ignore[no-untyped-def]
            captured["callback"] = callback

        monkeypatch.setattr(app, "push_screen", fake_push_screen)
        app.on_git_info_panel_worktree_changed(_make_event(other, tmp_path))
        await pilot.pause()

        # cancel コールバック
        captured["callback"]("cancel")  # type: ignore[operator]
        await pilot.pause()
        assert apply_calls == []
        assert app.root_path == tmp_path
        # _rollback_select 経由で Select.value が old_path 文字列に戻っている。
        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        assert select.value == str(tmp_path)


async def test_on_worktree_changed_dirty_save_chains_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 dirty=True で save 選択 → save() → Saved → _apply_worktree_switch。"""
    other = tmp_path / "other"
    other.mkdir()
    target = tmp_path / "a.txt"
    target.write_text("a")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    apply_calls: list[Path] = []
    save_calls: list[int] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        pane = pilot.app.query_one(FileViewPane)
        pane.load_file(target)
        await pilot.pause()
        pane.dirty = True

        monkeypatch.setattr(
            app, "_apply_worktree_switch", lambda p: apply_calls.append(p)
        )

        # FileViewPane.save() を観測スタブ化し、Saved Message を post。
        def fake_save() -> None:
            save_calls.append(1)
            pane.post_message(FileViewPane.Saved())

        monkeypatch.setattr(pane, "save", fake_save)

        captured: dict[str, object] = {}

        def fake_push_screen(screen, callback):  # type: ignore[no-untyped-def]
            captured["callback"] = callback

        monkeypatch.setattr(app, "push_screen", fake_push_screen)
        app.on_git_info_panel_worktree_changed(_make_event(other, tmp_path))
        await pilot.pause()

        captured["callback"]("save")  # type: ignore[operator]
        # save 直後 _pending_switch_path が立っていること。
        assert app._pending_switch_path == other
        await pilot.pause()
        # Saved を受けて _apply_worktree_switch が呼ばれ、pending がクリアされる。
        assert save_calls == [1]
        assert apply_calls == [other]
        assert app._pending_switch_path is None


async def test_on_worktree_changed_missing_path_notifies_and_rolls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 new_path.exists()==False のとき notify_error + ロールバック。"""
    missing = tmp_path / "missing"  # mkdir しない
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    apply_calls: list[Path] = []
    err_calls: list[str] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        monkeypatch.setattr(
            app, "_apply_worktree_switch", lambda p: apply_calls.append(p)
        )
        monkeypatch.setattr(app, "_notify_error", lambda msg: err_calls.append(msg))

        app.on_git_info_panel_worktree_changed(_make_event(missing, tmp_path))
        await pilot.pause()

        assert apply_calls == []
        assert len(err_calls) == 1
        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        assert select.value == str(tmp_path)


async def test_rollback_select_prevents_double_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """🔵 _rollback_select 内 Select.value 代入で Select.Changed が再発火しない。"""
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    handler_calls: list[Path] = []
    async with app.run_test() as pilot:
        await pilot.pause()
        from textual.widgets import Select

        select = pilot.app.query_one("#git-header-select", Select)
        # Select.set_options に other を含める (現在 cwd と other) ことで value
        # 代入が許される選択肢にする。
        select.set_options(
            [
                ("main", str(tmp_path)),
                ("other", str(other)),
            ]
        )
        select.value = str(other)
        await pilot.pause()

        # ハンドラを観測用に差し替える。本物の挙動 (notify_error 等) は不要。
        def observe(event: GitInfoPanel.WorktreeChanged) -> None:
            handler_calls.append(event.new_path)

        monkeypatch.setattr(app, "on_git_info_panel_worktree_changed", observe)

        # _rollback_select で old_path (=tmp_path) に戻す。
        before_count = len(handler_calls)
        app._rollback_select(tmp_path)
        await pilot.pause()
        # prevent ブロック内の代入なので Changed は post されず、handler 増えない。
        assert len(handler_calls) == before_count
        assert select.value == str(tmp_path)
