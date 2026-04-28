"""TASK-004 / view-diff-history-nav: worktree 切替時の履歴クリア (PRD US-4) テスト.

🔵 Intent: worktree 切替で root が差し替わったタイミングで FileHistory が空に
なり、◀ / ▶ 両ボタンが disabled に戻ること、切替直後の action_history_back
呼び出しが no-op で例外を投げないことを保証する。

xdist_group は既存の test_tui_app_worktree_switch.py と同じ
`textual_tui_app_g` を採用。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Button

from aidd_fv.commands.tui_app import TuiApp

pytestmark = pytest.mark.xdist_group("textual_tui_app_g")


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path に隔離する fixture."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def _make_files(root: Path) -> tuple[Path, Path]:
    """🔵 root 直下に A, B 2ファイルを生成して返す."""
    a = root / "a.txt"
    b = root / "b.txt"
    a.write_text("alpha line 1\nalpha line 2\n", encoding="utf-8")
    b.write_text("beta line 1\nbeta line 2\n", encoding="utf-8")
    return a, b


async def test_worktree_switch_clears_history(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 PRD US-4: A → B 開いた後 worktree 切替で can_go_back/forward 共に False."""
    a, b = _make_files(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        # 切替前: back に 1 件積まれている
        assert pilot.app._file_history.can_go_back is True

        pilot.app._apply_worktree_switch(other)
        await pilot.pause()

        assert pilot.app._file_history.can_go_back is False
        assert pilot.app._file_history.can_go_forward is False


async def test_worktree_switch_disables_history_buttons(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 PRD US-4: 切替直後 ◀ / ▶ ボタンが両方 disabled に戻る."""
    a, b = _make_files(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        # back に 1 件積まれた状態で ◀ は enabled になっているはず
        back_btn = pilot.app.query_one("#history-back", Button)
        assert back_btn.disabled is False

        pilot.app._apply_worktree_switch(other)
        await pilot.pause()

        back_btn = pilot.app.query_one("#history-back", Button)
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert back_btn.disabled is True
        assert forward_btn.disabled is True


async def test_worktree_switch_then_history_back_is_noop(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 PRD US-4: 切替直後 action_history_back を呼んでも例外なく no-op."""
    a, b = _make_files(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app._apply_worktree_switch(other)
        await pilot.pause()

        # 例外を投げないこと
        pilot.app.action_history_back()
        await pilot.pause()
        pilot.app.action_history_forward()
        await pilot.pause()

        # ボタン状態は disabled のまま
        back_btn = pilot.app.query_one("#history-back", Button)
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert back_btn.disabled is True
        assert forward_btn.disabled is True


def test_reset_history_clears_file_history_directly(tmp_path: Path) -> None:
    """🔵 reset_history はメソッド単体で _file_history.clear() を呼ぶ.

    pilot を起こさず、_try_query が常に None を返す軽量経路で reset_history
    が例外なく履歴をクリアできることを検証する。
    """
    from aidd_fv.commands.tui_file_history import FileHistory, HistoryEntry

    class _StubApp:
        def __init__(self) -> None:
            self._file_history = FileHistory()

        def _try_query(self, type_: object) -> None:
            return None

    stub = _StubApp()
    stub._file_history.push(
        HistoryEntry(file_path=tmp_path / "a.txt", mode="view", cursor_line=0)
    )
    assert stub._file_history.can_go_back is True

    # TuiApp.reset_history を bound 状態で呼び出す。
    TuiApp.reset_history(stub)  # type: ignore[arg-type]

    assert stub._file_history.can_go_back is False
    assert stub._file_history.can_go_forward is False
