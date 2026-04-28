"""Plan tui-full-reload Task 004: Ctrl+R 全体リロード E2E.

🔵 Intent: PRD §7.2 のシナリオを Pilot で 1:1 に固定する。
- 追加/削除反映、検索結果クリア、展開保持 (best-effort)、
  current_path 維持、削除パスでのクラッシュ無し をガードする。
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from textual.widgets import OptionList, Static

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.tui_full_reload import collect_expanded_paths
from aidd_fv.commands.widgets.explorer_tree import _ExplorerTree
from aidd_fv.commands.widgets.search_result_panel import SearchResultPanel
from aidd_fv.services.search_service import (
    FileNameHit,
    GrepHit,
    SearchQuery,
    SearchResult,
)

pytestmark = pytest.mark.xdist_group("textual_tui_app_e")


def _tree_paths(tree: _ExplorerTree) -> set[Path]:
    """🔵 ツリー全ノードの絶対パスをセットで収集する。

    DFS で `root.children` を再帰し、`data.path` を resolve して集める。
    展開状態に関係なく、Textual が把握しているノード全てが対象。
    """
    paths: set[Path] = set()

    def _walk(node: object) -> None:
        for child in getattr(node, "children", []):
            data = getattr(child, "data", None)
            if data is not None:
                raw = getattr(data, "path", None)
                if raw is not None:
                    try:
                        paths.add(Path(raw).resolve())
                    except OSError:
                        paths.add(Path(raw))
            _walk(child)

    _walk(tree.root)
    return paths


async def _wait_workers(pilot: object) -> None:
    """🔵 worker 完了を best-effort で待つ。

    apply_full_reload は `app.run_worker(_restore(), exclusive=False)` で
    tree.reload + reveal_path ループを起こす。`pilot.pause()` を複数回打つ
    ことで Textual のイベントループに worker と `call_after_refresh` を
    消化させる。`workers.wait_for_complete()` は AI ペイン等の他 worker と
    干渉してハングするため使わない。
    """
    for _ in range(20):
        await pilot.pause()  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# シナリオ1: 追加反映
# ---------------------------------------------------------------------------


async def test_ctrl_r_reflects_added_file(tmp_path: Path) -> None:
    """🔵 外部で `new.txt` 作成 → Ctrl+R → ツリーに `new.txt` が出現."""
    (tmp_path / "existing.txt").write_text("old\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        tree.root.expand()
        await pilot.pause()
        before = _tree_paths(tree)
        # 外部でファイル追加
        new_file = tmp_path / "new.txt"
        new_file.write_text("hello\n", encoding="utf-8")
        # Ctrl+R で全体リロード
        await pilot.press("ctrl+r")
        await _wait_workers(pilot)
        tree.root.expand()
        await pilot.pause()
        after = _tree_paths(tree)
        # 🔵 追加ファイルがツリーに含まれていること
        assert new_file.resolve() in after
        # 🔵 既存ファイルは引き続き存在
        assert (tmp_path / "existing.txt").resolve() in after
        del before  # before との差分は assert に直接書かないが参照だけ残す


# ---------------------------------------------------------------------------
# シナリオ2: 削除反映
# ---------------------------------------------------------------------------


async def test_ctrl_r_reflects_removed_file(tmp_path: Path) -> None:
    """🔵 起動後にファイル削除 → Ctrl+R → ツリーから消える."""
    target = tmp_path / "doomed.txt"
    target.write_text("bye\n", encoding="utf-8")
    (tmp_path / "keep.txt").write_text("keep\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        tree.root.expand()
        await pilot.pause()
        assert target.resolve() in _tree_paths(tree)
        # 外部でファイル削除
        target.unlink()
        await pilot.press("ctrl+r")
        await _wait_workers(pilot)
        tree.root.expand()
        await pilot.pause()
        after = _tree_paths(tree)
        assert target.resolve() not in after
        assert (tmp_path / "keep.txt").resolve() in after


# ---------------------------------------------------------------------------
# シナリオ3: 検索結果クリア
# ---------------------------------------------------------------------------


async def test_ctrl_r_clears_search_results(tmp_path: Path) -> None:
    """🔵 SearchResultPanel.update() で結果を入れる → Ctrl+R → OptionList 空."""
    (tmp_path / "a.txt").write_text("hello world\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # 🔵 SearchResultPanel は #git ⇄ #search-result swap で動的にマウント
        # される。SearchController.enter_search_mode で投入する。
        query = SearchQuery(keyword="hello", root=tmp_path)
        result = SearchResult(
            query=query,
            file_name_hits=(FileNameHit(path=Path("a.txt")),),
            grep_hits=(
                GrepHit(
                    path=Path("a.txt"),
                    line=1,
                    before=(),
                    matched="hello world",
                    after=(),
                ),
            ),
            file_name_truncated=False,
            grep_truncated=False,
        )
        pilot.app._search_controller.enter_search_mode(result)
        await pilot.pause()
        panel = pilot.app.query_one(SearchResultPanel)
        files_list = panel.query_one("#files", OptionList)
        matches_list = panel.query_one("#matches", OptionList)
        # ヒットが入っている前提
        assert files_list.option_count >= 1
        assert matches_list.option_count >= 1
        # 🔵 Ctrl+R で全体リロード → clear() が呼ばれて空になる
        await pilot.press("ctrl+r")
        await _wait_workers(pilot)
        # 🔵 panel は remove されず存在し続け、OptionList は空のはず
        panel = pilot.app.query_one(SearchResultPanel)
        files_list = panel.query_one("#files", OptionList)
        matches_list = panel.query_one("#matches", OptionList)
        assert files_list.option_count == 0
        assert matches_list.option_count == 0
        keyword_header = panel.query_one("#keyword-header", Static)
        assert str(keyword_header.render()) == ""


# ---------------------------------------------------------------------------
# シナリオ4: 展開保持 (best-effort)
# ---------------------------------------------------------------------------


async def test_ctrl_r_preserves_expansion_best_effort(tmp_path: Path) -> None:
    """🔵 サブディレクトリを展開 → Ctrl+R → 同じパスが展開リストに残る."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "inner.txt").write_text("inner\n", encoding="utf-8")
    (tmp_path / "top.txt").write_text("top\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        # 🔵 reveal_path で sub まで展開
        tree.reveal_path(sub)
        await _wait_workers(pilot)
        # 🔵 reveal_path は target ノード自体を expand しない (select_node のみ)。
        # 展開保持テストの前提として sub を明示的に expand する。
        for child in tree.root.children:
            if (
                child.data is not None
                and Path(child.data.path).resolve() == sub.resolve()
            ):
                child.expand()
                break
        await pilot.pause()
        expanded_before = collect_expanded_paths(tree)
        assert any(p.resolve() == sub.resolve() for p in expanded_before), (
            f"sub should be expanded before reload; got {expanded_before}"
        )
        # 🔵 Ctrl+R で全体リロード
        await pilot.press("ctrl+r")
        # reload 後の reveal_path / 再展開は call_after_refresh と
        # DirectoryTree 内部 loader をまたぐため、十分な pause を消化する。
        for _ in range(40):
            await pilot.pause()
        expanded_after = collect_expanded_paths(tree)
        # 🔵 best-effort: 少なくとも先頭の 1 階層 (sub) が再展開されている
        assert any(p.resolve() == sub.resolve() for p in expanded_after), (
            f"sub should remain expanded after reload; got {expanded_after}"
        )


# ---------------------------------------------------------------------------
# シナリオ5: current_path 維持
# ---------------------------------------------------------------------------


async def test_ctrl_r_preserves_current_path_selection(tmp_path: Path) -> None:
    """🔵 ファイルを開いた状態で Ctrl+R → current_path 同一、titlebar 表示変化なし."""
    target = tmp_path / "focus.txt"
    target.write_text("focus me\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        # current_path をセット
        pilot.app.current_path = target
        await pilot.pause()
        before_path = pilot.app.current_path
        before_label = pilot.app.query_one("#file-view-path", Static)
        before_text = str(before_label.render())
        assert before_path == target
        # Ctrl+R
        await pilot.press("ctrl+r")
        await _wait_workers(pilot)
        # 🔵 current_path が維持されている
        assert pilot.app.current_path == before_path
        # 🔵 titlebar 表示も変わらない
        after_label = pilot.app.query_one("#file-view-path", Static)
        after_text = str(after_label.render())
        assert after_text == before_text


# ---------------------------------------------------------------------------
# シナリオ6: 削除パスでクラッシュしない
# ---------------------------------------------------------------------------


async def test_ctrl_r_does_not_crash_on_externally_deleted_path(
    tmp_path: Path,
) -> None:
    """🔵 サブディレクトリ展開 → rmtree で削除 → Ctrl+R → 落ちず、消える."""
    sub = tmp_path / "gone"
    sub.mkdir()
    (sub / "inside.txt").write_text("x\n", encoding="utf-8")
    (tmp_path / "alive.txt").write_text("alive\n", encoding="utf-8")
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        tree = pilot.app.query_one("#tree", _ExplorerTree)
        tree.reveal_path(sub)
        await _wait_workers(pilot)
        # 外部削除
        shutil.rmtree(sub)
        # Ctrl+R で全体リロード (例外で落ちないこと)
        await pilot.press("ctrl+r")
        await _wait_workers(pilot)
        tree.root.expand()
        await pilot.pause()
        # 🔵 アプリは生きている (query_one が成功する)
        assert pilot.app.query_one("#tree", _ExplorerTree) is tree
        # 🔵 削除ディレクトリがツリーから消えている
        after = _tree_paths(tree)
        assert sub.resolve() not in after
        # 🔵 兄弟は残る
        assert (tmp_path / "alive.txt").resolve() in after
