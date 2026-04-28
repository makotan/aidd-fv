"""TASK-003 / view-diff-history-nav: TuiApp 履歴ナビゲーション単体テスト.

🔵 Pilot ベースで TuiApp を起動し、ファイル選択 / タブ切替 / Back/Forward の
組合せを検証する。XDG_CONFIG_HOME を tmp_path に向けて副作用を分離する。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Button, TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.file_view_pane import FileViewPane

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path に隔離する fixture."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def _make_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    """🔵 3 つのテキストファイル (A, B, C) を生成して返す."""
    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    c = tmp_path / "c.txt"
    a.write_text("alpha line 1\nalpha line 2\nalpha line 3\n", encoding="utf-8")
    b.write_text("beta line 1\nbeta line 2\nbeta line 3\n", encoding="utf-8")
    c.write_text("gamma line 1\ngamma line 2\ngamma line 3\n", encoding="utf-8")
    return a, b, c


async def test_initial_state_no_history(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 起動直後: can_go_back/forward False, ボタン両方 disabled."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert pilot.app._file_history.can_go_back is False
        assert pilot.app._file_history.can_go_forward is False
        back_btn = pilot.app.query_one("#history-back", Button)
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert back_btn.disabled is True
        assert forward_btn.disabled is True


async def test_two_files_enables_back(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 ファイル A → B 選択で can_go_back=True / Back ボタン enabled."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        assert pilot.app._file_history.can_go_back is True
        assert pilot.app._file_history.can_go_forward is False
        back_btn = pilot.app.query_one("#history-back", Button)
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert back_btn.disabled is False
        assert forward_btn.disabled is True


async def test_back_restores_previous_file(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 A → B → back: current_path == A, can_go_forward=True, ▶ enabled."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app.action_history_back()
        await pilot.pause()
        assert pilot.app.current_path == a
        assert pilot.app._file_history.can_go_forward is True
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert forward_btn.disabled is False


async def test_forward_after_back(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 A → B → back → forward: current_path == B, ▶ disabled, ◀ enabled."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app.action_history_back()
        await pilot.pause()
        pilot.app.action_history_forward()
        await pilot.pause()
        assert pilot.app.current_path == b
        assert pilot.app._file_history.can_go_back is True
        assert pilot.app._file_history.can_go_forward is False
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert forward_btn.disabled is True


async def test_new_file_after_back_clears_forward(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 A → B → back → C 選択: forward 破棄され can_go_forward=False."""
    a, b, c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app.action_history_back()
        await pilot.pause()
        pilot.app.current_path = c
        await pilot.pause()
        assert pilot.app._file_history.can_go_forward is False
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert forward_btn.disabled is True


async def test_diff_mode_persisted_on_back(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 A(view) → A の Diff タブ切替 → B → back: A の mode==diff で復元."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        # Diff タブに切替 → on_tabbed_content_tab_activated 経由で
        # update_current が back 末尾の mode を上書きする。
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        tabs.active = "diff-tab"
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app.action_history_back()
        await pilot.pause()
        assert pilot.app.current_path == a
        # 復元先のタブが diff-tab になっていること。
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        assert tabs.active == "diff-tab"


async def test_history_back_empty_is_noop(isolated_xdg: Path, tmp_path: Path) -> None:
    """🔵 履歴空で action_history_back: 例外なく no-op、ボタン disabled のまま."""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # 例外を投げないことを確認。
        pilot.app.action_history_back()
        await pilot.pause()
        pilot.app.action_history_forward()
        await pilot.pause()
        back_btn = pilot.app.query_one("#history-back", Button)
        forward_btn = pilot.app.query_one("#history-forward", Button)
        assert back_btn.disabled is True
        assert forward_btn.disabled is True


async def test_navigating_flag_suppresses_double_push(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 _navigate_to 中の watch_current_path 二重 push が抑止される.

    A → B → back の back スタックは 0 件 (A は forward に移動)、forward は 1 件。
    もし _navigating で抑止されないと back に B 由来の余計なエントリが追加される。
    """
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        # back 前: back=[A], forward=[]
        assert pilot.app._file_history.can_go_back is True
        assert pilot.app._file_history.can_go_forward is False
        pilot.app.action_history_back()
        await pilot.pause()
        # back 後: back=[], forward=[B]
        assert pilot.app._file_history.can_go_back is False
        assert pilot.app._file_history.can_go_forward is True


async def test_button_click_triggers_history_back(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 Button.Pressed("#history-back") → action_history_back と同等."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        await pilot.click("#history-back")
        await pilot.pause()
        assert pilot.app.current_path == a
        assert pilot.app._file_history.can_go_forward is True


async def test_button_click_triggers_history_forward(
    isolated_xdg: Path, tmp_path: Path
) -> None:
    """🔵 Button.Pressed("#history-forward") → action_history_forward と同等."""
    a, b, _c = _make_files(tmp_path)
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        pilot.app.current_path = a
        await pilot.pause()
        pilot.app.current_path = b
        await pilot.pause()
        pilot.app.action_history_back()
        await pilot.pause()
        await pilot.click("#history-forward")
        await pilot.pause()
        assert pilot.app.current_path == b
        assert pilot.app._file_history.can_go_forward is False


# ---------------------------------------------------------------------------
# defensive branches (FileViewPane 未マウント / 各種 None ガード) — pilot 不要
# 直接 app をスタブ化して helper 関数を呼ぶ。


class _StubApp:
    """🔵 tui_history_nav の helper を直接呼ぶための最小スタブ。

    `_try_query` が常に None を返すため、FileViewPane 未マウント相当の挙動を
    再現できる。これにより defensive な早期 return 経路を網羅する。
    """

    def __init__(self) -> None:
        from aidd_fv.commands.tui_file_history import FileHistory

        self._file_history = FileHistory()
        self._navigating = False
        self.current_path: Path | None = None

    def _try_query(self, type_: object) -> None:
        return None


def test_push_old_path_during_navigating_is_noop(tmp_path: Path) -> None:
    """🔵 _navigating=True 中の push は一切履歴を増やさない."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    stub._navigating = True
    _hn.push_old_path_to_history(stub, tmp_path / "a.txt")
    assert stub._file_history.can_go_back is False


def test_push_old_path_none_is_noop(tmp_path: Path) -> None:
    """🔵 old が None (起動直後) では履歴に積まれない."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    _hn.push_old_path_to_history(stub, None)
    assert stub._file_history.can_go_back is False


def test_push_old_path_for_directory_is_noop(tmp_path: Path) -> None:
    """🔵 old が is_dir() の場合は _snapshot_entry が None を返し no-op."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    _hn.push_old_path_to_history(stub, tmp_path)  # tmp_path 自体はディレクトリ
    assert stub._file_history.can_go_back is False


def test_push_old_path_without_pane_is_noop(tmp_path: Path) -> None:
    """🔵 FileViewPane 未マウントなら _snapshot_entry は None を返す."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    f = tmp_path / "a.txt"
    f.write_text("hi", encoding="utf-8")
    _hn.push_old_path_to_history(stub, f)
    assert stub._file_history.can_go_back is False


def test_history_back_no_history_returns_early() -> None:
    """🔵 can_go_back が False のときは即 return."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    _hn.history_back(stub)  # 例外なく完了


def test_history_back_current_path_none_returns_early(tmp_path: Path) -> None:
    """🔵 can_go_back=True でも current_path None ならスナップ取れず return。"""
    from aidd_fv.commands import tui_file_history as _fh
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    # back に 1 件積んで can_go_back=True に。
    stub._file_history.push(
        _fh.HistoryEntry(file_path=tmp_path / "a.txt", mode="view", cursor_line=0)
    )
    stub.current_path = None
    _hn.history_back(stub)


def test_history_forward_no_history_returns_early() -> None:
    """🔵 can_go_forward が False のときは即 return."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    _hn.history_forward(stub)


def test_history_forward_current_path_none_returns_early(tmp_path: Path) -> None:
    """🔵 forward に積みつつ current_path None で return."""
    from aidd_fv.commands import tui_file_history as _fh
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    # forward を直接生やすために go_back 経由で構成する。
    stub._file_history.push(
        _fh.HistoryEntry(file_path=tmp_path / "a.txt", mode="view", cursor_line=0)
    )
    cur = _fh.HistoryEntry(file_path=tmp_path / "b.txt", mode="view", cursor_line=0)
    stub._file_history.go_back(cur)  # forward に b が積まれる
    stub.current_path = None
    _hn.history_forward(stub)


def test_refresh_history_buttons_without_pane_is_noop() -> None:
    """🔵 FileViewPane 未マウントでも例外を投げない."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    _hn.refresh_history_buttons(stub)


def test_current_cursor_line_without_pane_returns_zero() -> None:
    """🔵 FileViewPane 未マウントなら 0 を返す."""
    from aidd_fv.commands.tui_history_nav import _current_cursor_line

    stub = _StubApp()
    assert _current_cursor_line(stub) == 0


def test_current_view_mode_without_pane_returns_view() -> None:
    """🔵 FileViewPane 未マウントなら "view" を返す."""
    from aidd_fv.commands.tui_history_nav import _current_view_mode

    stub = _StubApp()
    assert _current_view_mode(stub) == "view"


def test_update_current_mode_during_navigating_is_noop(tmp_path: Path) -> None:
    """🔵 _navigating 中の TabActivated は update_current を呼ばない."""
    from aidd_fv.commands import tui_file_history as _fh
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    stub._navigating = True
    stub.current_path = tmp_path / "a.txt"
    stub._file_history.push(
        _fh.HistoryEntry(file_path=tmp_path / "a.txt", mode="view", cursor_line=0)
    )

    class _FakeEvent:
        pane = type("P", (), {"id": "diff-tab"})()

    _hn.update_current_mode(stub, _FakeEvent())  # type: ignore[arg-type]
    # _navigating で抑止されたため、mode は view のまま (push 時の値)。


def test_update_current_mode_unknown_pane_is_noop(tmp_path: Path) -> None:
    """🔵 view-tab / diff-tab 以外の pane id は no-op."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()
    stub.current_path = tmp_path / "a.txt"

    class _FakeEvent:
        pane = type("P", (), {"id": "other-tab"})()

    _hn.update_current_mode(stub, _FakeEvent())  # type: ignore[arg-type]


def test_update_current_mode_current_path_none_is_noop() -> None:
    """🔵 current_path None で update_current_mode は no-op."""
    from aidd_fv.commands import tui_history_nav as _hn

    stub = _StubApp()

    class _FakeEvent:
        pane = type("P", (), {"id": "view-tab"})()

    _hn.update_current_mode(stub, _FakeEvent())  # type: ignore[arg-type]
