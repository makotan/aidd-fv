"""Tests for `tui_full_reload.apply_full_reload` (Plan tui-full-reload Task 003).

🔵 Intent: PRD §5.3 — Ctrl+R 全体リロードのオーケストレーションを検証する。
本ファイルでは Pilot 統合は扱わず、`apply_full_reload` のロジック (各 widget
の呼び分け / worker への expanded スナップショット引継ぎ / 例外握りつぶし)
を Mock/Spy で単体検証する。Pilot 統合は Task 004 で別途扱う。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from aidd_fv.commands.tui_full_reload import apply_full_reload
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel

# 🔵 Pilot は使わないが、Textual import パスを巻き込むため group を宣言。
pytestmark = pytest.mark.xdist_group("textual_tui_app_d")


class _AwaitableNoop:
    """🔵 `await tree.reload()` を満たす最小の awaitable。"""

    def __await__(self):  # type: ignore[no-untyped-def]
        if False:
            yield None
        return None


def _make_app(
    *,
    tree=None,
    pane=None,
    panel=None,
    search=None,
    current_path: Path | None = None,
    capture_worker: list | None = None,
):  # type: ignore[no-untyped-def]
    """🔵 `_try_query(type_)` ベースで widget を返す擬似 App を組み立てる。

    `run_worker` は coroutine を即時実行せず capture_worker に格納する
    (test 側で明示的に await できるよう制御するため)。
    """

    mapping = {
        _ExplorerTree: tree,
        FileViewPane: pane,
        GitInfoPanel: panel,
        SearchResultPanel: search,
    }

    def _try_query(type_):  # type: ignore[no-untyped-def]
        return mapping.get(type_)

    def _try_query_id(_id, _type):  # type: ignore[no-untyped-def]
        # 🔵 git-header-select は本テストではモックしないので常に None。
        #    apply_full_reload は select=None ならフォールバックで refresh_status
        #    を直接呼ぶため、テストの assert (refresh_status 1 回呼出) が成立する。
        return None

    workers: list = capture_worker if capture_worker is not None else []

    def _run_worker(coro, *args, **kwargs):  # type: ignore[no-untyped-def]
        workers.append((coro, args, kwargs))

    return SimpleNamespace(
        _try_query=_try_query,
        _try_query_id=_try_query_id,
        run_worker=_run_worker,
        current_path=current_path,
        _workers=workers,
    )


def _make_tree(reload_result=None):  # type: ignore[no-untyped-def]
    """🔵 `tree.reload` が awaitable を返し、reveal_path/refresh_git_status を
    spy できる擬似 Tree を作る。"""

    tree = MagicMock(spec=["reload", "reveal_path", "refresh_git_status"])
    tree.reload = MagicMock(
        return_value=reload_result if reload_result is not None else _AwaitableNoop()
    )
    return tree


# ---------------------------------------------------------------------------
# 1. 空のアプリ状態でも例外を投げない
# ---------------------------------------------------------------------------


def test_apply_full_reload_silent_when_all_widgets_missing() -> None:
    # 🔵 widget が一切 mount されていない (mount 前 / トグル非表示) ケース。
    app = _make_app()
    apply_full_reload(app)  # 例外を投げないことが期待値。
    # worker は tree が無いのでスケジュールされない。
    assert app._workers == []


# ---------------------------------------------------------------------------
# 2. 5 ステップが正しく呼び分けられる
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_apply_full_reload_invokes_all_five_steps(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # 🔵 各 widget が存在するケース。Step 1/4/5 は sync、Step 3 は worker。
    pane = MagicMock(spec=["reload"])
    tree = _make_tree()
    panel = MagicMock(spec=["refresh_status"])
    search = MagicMock(spec=["clear"])

    # 🟡 collect_expanded_paths を monkeypatch して固定値を返す。
    expanded_fixed = [Path("/x/a"), Path("/x/a/b")]
    import aidd_fv.commands.tui_full_reload as mod

    monkeypatch.setattr(mod, "collect_expanded_paths", lambda t: list(expanded_fixed))

    workers: list = []
    app = _make_app(
        tree=tree,
        pane=pane,
        panel=panel,
        search=search,
        current_path=Path("/x/a/b/c.txt"),
        capture_worker=workers,
    )

    apply_full_reload(app)

    # Step 1: pane.reload (sync)
    pane.reload.assert_called_once_with()
    # Step 4: panel.refresh_status (sync)
    panel.refresh_status.assert_called_once_with()
    # Step 5: search.clear (sync)
    search.clear.assert_called_once_with()
    # Step 3: worker が 1 回スケジュールされている。
    assert len(workers) == 1
    coro, _args, kwargs = workers[0]
    # 🟡 PRD: exclusive=False。
    assert kwargs.get("exclusive") is False

    # worker を実行して tree 側 step を検証する。
    await coro
    tree.reload.assert_called_once_with()
    # reveal_path: expanded 2 件 + current_path 1 件 = 3 回。
    assert tree.reveal_path.call_count == 3
    # 順序: expanded[0], expanded[1], current_path。
    called_args = [c.args[0] for c in tree.reveal_path.call_args_list]
    assert called_args == [
        Path("/x/a"),
        Path("/x/a/b"),
        Path("/x/a/b/c.txt"),
    ]
    tree.refresh_git_status.assert_called_once_with()


# ---------------------------------------------------------------------------
# 3. expanded のスナップショット (リストコピー) がワーカークロージャに保持される
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_uses_snapshot_of_expanded(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    tree = _make_tree()
    pane = MagicMock(spec=["reload"])
    panel = MagicMock(spec=["refresh_status"])
    search = MagicMock(spec=["clear"])

    # 🔵 mutable な list を返し、apply_full_reload 後に外側から変更しても
    # worker 側のスナップショットは影響を受けないことを確認する。
    source: list[Path] = [Path("/snap/a"), Path("/snap/b")]

    import aidd_fv.commands.tui_full_reload as mod

    # collect_expanded_paths は本物 (内部で list を返す) でも良いが、
    # ここでは可変な参照を返すフェイクで「外部変化に追従しないこと」を強調する。
    monkeypatch.setattr(mod, "collect_expanded_paths", lambda t: source)

    workers: list = []
    app = _make_app(
        tree=tree,
        pane=pane,
        panel=panel,
        search=search,
        current_path=None,
        capture_worker=workers,
    )

    apply_full_reload(app)

    # apply_full_reload 後に外部から source を破壊的に変更。
    source.clear()
    source.append(Path("/snap/EVIL"))

    coro, _a, _k = workers[0]
    await coro

    called_args = [c.args[0] for c in tree.reveal_path.call_args_list]
    # スナップショットされた値 (a, b) のみが見えるべき。EVIL は混入しない。
    assert called_args == [Path("/snap/a"), Path("/snap/b")]


# ---------------------------------------------------------------------------
# 4. reveal_path 例外で worker 全体がクラッシュしない
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_suppresses_reveal_path_exceptions(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    tree = _make_tree()
    # 全ての reveal_path 呼び出しで例外を投げる。
    tree.reveal_path = MagicMock(side_effect=RuntimeError("boom"))

    pane = MagicMock(spec=["reload"])
    panel = MagicMock(spec=["refresh_status"])
    search = MagicMock(spec=["clear"])

    import aidd_fv.commands.tui_full_reload as mod

    monkeypatch.setattr(
        mod,
        "collect_expanded_paths",
        lambda t: [Path("/p1"), Path("/p2")],
    )

    workers: list = []
    app = _make_app(
        tree=tree,
        pane=pane,
        panel=panel,
        search=search,
        current_path=Path("/p3.txt"),
        capture_worker=workers,
    )

    apply_full_reload(app)
    coro, _a, _k = workers[0]
    # 例外で worker 全体がクラッシュしないこと。
    await coro

    # 全 reveal_path が試行された。
    assert tree.reveal_path.call_count == 3
    # refresh_git_status は最終的に呼ばれる。
    tree.refresh_git_status.assert_called_once_with()


# ---------------------------------------------------------------------------
# 5. current_path is None の場合は current_path の reveal_path がスキップ
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_skips_current_path_when_none(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    tree = _make_tree()
    pane = MagicMock(spec=["reload"])
    panel = MagicMock(spec=["refresh_status"])
    search = MagicMock(spec=["clear"])

    import aidd_fv.commands.tui_full_reload as mod

    monkeypatch.setattr(
        mod,
        "collect_expanded_paths",
        lambda t: [Path("/q/a")],
    )

    workers: list = []
    app = _make_app(
        tree=tree,
        pane=pane,
        panel=panel,
        search=search,
        current_path=None,
        capture_worker=workers,
    )

    apply_full_reload(app)
    coro, _a, _k = workers[0]
    await coro

    # expanded 1 件のみ reveal_path される (current_path のスキップを確認)。
    assert tree.reveal_path.call_count == 1
    assert tree.reveal_path.call_args_list[0].args[0] == Path("/q/a")
    tree.refresh_git_status.assert_called_once_with()


# ---------------------------------------------------------------------------
# 補助: 一部の widget だけ存在するケースでも他ステップは進む
# ---------------------------------------------------------------------------


def test_partial_widgets_progress_each_step_independently() -> None:
    # 🔵 例: pane だけマウント。他は None でも例外なく Step 1 だけ実行される。
    pane = MagicMock(spec=["reload"])
    app = _make_app(pane=pane)
    apply_full_reload(app)
    pane.reload.assert_called_once_with()
    # tree が無いので worker は走らない。
    assert app._workers == []


# ---------------------------------------------------------------------------
# 6. リロード時に refresh_status が Select.Changed を抑止する prevent ブロック
#    内で呼ばれること (worktree 未存在時の不要な notify_error を抑止する)
# ---------------------------------------------------------------------------


def test_refresh_status_wrapped_in_prevent_when_select_present() -> None:
    """🔵 Plan click-to-copy-path 隣接の bugfix:
    Ctrl+R リロード時に GitInfoPanel.refresh_status が Select の prevent
    ブロック内で呼ばれることを確認する。これにより set_options + value
    再設定が Select.Changed → WorktreeChanged を post せず、
    handle_worktree_changed の `worktree が存在しません` notify_error が
    AI ペインに出るのを抑止する。
    """
    panel = MagicMock(spec=["refresh_status"])

    # Select の prevent コンテキストを spy する fake。
    class _FakeSelect:
        def __init__(self) -> None:
            self.entered = 0
            self.exited = 0

        def prevent(self, _msg_type):  # type: ignore[no-untyped-def]
            outer = self

            class _Ctx:
                def __enter__(self_inner):  # type: ignore[no-untyped-def]
                    outer.entered += 1
                    return self_inner

                def __exit__(self_inner, *_a):  # type: ignore[no-untyped-def]
                    outer.exited += 1
                    return False

            return _Ctx()

    fake_select = _FakeSelect()

    app = _make_app(panel=panel)

    # _try_query_id は Select の id 指定で fake_select を返す。
    def _try_query_id(_id, _type):  # type: ignore[no-untyped-def]
        return fake_select

    app._try_query_id = _try_query_id  # type: ignore[attr-defined]

    apply_full_reload(app)

    # refresh_status が prevent ブロック内で 1 回呼ばれた。
    assert fake_select.entered == 1
    assert fake_select.exited == 1
    panel.refresh_status.assert_called_once_with()
