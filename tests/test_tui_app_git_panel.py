"""TASK-006: TuiApp と GitInfoPanel.FileChosen の統合テスト。

🔵 Intent: 実 git リポジトリで `GitInfoPanel` の OptionList をキー操作で選択し、
`TuiApp.on_git_info_panel_file_chosen` が
(1) `current_path` を更新 → `FileViewPane.load_file` が呼ばれる,
(2) `_ExplorerTree.reveal_path` で左 Tree が同期する,
ことを検証する (FR-07 / PRD §5.3.5)。

linked worktree シナリオ・非 git シナリオ・Ctrl+G regression も併せて確認する。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from rich.text import Text
from textual.widgets import OptionList, Select, Static, TextArea

from aidd_fv.commands.tui_app import TuiApp, _ExplorerTree
from aidd_fv.commands.widgets.file_view_pane import FileViewPane
from aidd_fv.commands.widgets.git_info_panel import GitInfoPanel


def _git_env() -> dict[str, str]:
    """🔵 conftest._git_env と同じ。テスト独立化のため再定義する。"""
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _make_repo_with_changes(tmp_path: Path) -> Path:
    """🔵 git init → 1 ファイル commit → modify + untracked を追加した状態を作る。"""
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    a = tmp_path / "a.txt"
    a.write_text("hello\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "a.txt"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "commit", "-m", "initial"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    # modify a.txt + add untracked b.txt
    a.write_text("hello\nworld\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("untracked\n", encoding="utf-8")
    return tmp_path


def _renderable_text(panel: GitInfoPanel) -> str:
    """🔵 TASK-003 後: 非 git 時は Static 文字列、git 時は Select 選択中
    ラベルを返す。"""
    static = panel.query_one("#git-header-static", Static)
    if static.display:
        r = getattr(static, "_Static__content", None)
        return r.plain if isinstance(r, Text) else str(r)
    select = panel.query_one("#git-header-select", Select)
    for prompt, value in select._options:
        if isinstance(value, str) and value == select.value:
            return prompt.plain if isinstance(prompt, Text) else str(prompt)
    return ""


def _option_id_index(option_list: OptionList, abs_path: Path) -> int | None:
    for i in range(option_list.option_count):
        opt = option_list.get_option_at_index(i)
        if opt.id is not None and Path(opt.id) == abs_path:
            return i
    return None


# ---------------------------------------------------------------------------
# クリック連動シナリオ
# ---------------------------------------------------------------------------


async def test_file_chosen_updates_current_path_and_reveals_tree(
    tmp_path: Path,
) -> None:
    """🔵 FR-07: OptionList で Enter → current_path 更新 + Tree reveal。"""
    repo = _make_repo_with_changes(tmp_path)

    app = TuiApp(root_path=repo, agent=None, show_hidden=False, fio=None, git=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        option_list = panel.query_one("#git-list", OptionList)
        # 変更ファイルが 2 件 (modified + untracked) 並んでいるはず。
        assert option_list.option_count >= 2

        target = (repo / "a.txt").resolve()
        idx = _option_id_index(option_list, target)
        assert idx is not None, "a.txt が OptionList に見つからない"

        # OptionList にフォーカス → highlight を target に合わせて Enter で選択。
        option_list.focus()
        option_list.highlighted = idx
        await pilot.pause()
        await pilot.press("enter")
        # Message dispatch + reveal の段階展開を待つ。
        for _ in range(8):
            await pilot.pause()

        # 検証 1: current_path が選択ファイルに更新された。
        assert pilot.app.current_path is not None
        assert Path(pilot.app.current_path).resolve() == target

        # 検証 2: _ExplorerTree.cursor_node が target を指す。
        tree = pilot.app.query_one(_ExplorerTree)
        assert tree.cursor_node is not None
        assert tree.cursor_node.data is not None
        assert Path(tree.cursor_node.data.path).resolve() == target

        # 検証 3: FileViewPane が当該ファイル内容を表示している。
        pane = pilot.app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", TextArea)
        assert "hello" in ta.text


# ---------------------------------------------------------------------------
# linked worktree シナリオ
# ---------------------------------------------------------------------------


async def test_linked_worktree_header_shows_palm_icon(tmp_path: Path) -> None:
    """🔵 FR-04: linked worktree のヘッダは 🌴 + branch を表示する。"""
    repo = tmp_path / "main"
    repo.mkdir()
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=repo,
        check=True,
        capture_output=True,
        env=env,
    )
    (repo / "a.txt").write_text("hello\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "a.txt"], cwd=repo, check=True, capture_output=True, env=env
    )
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "commit", "-m", "initial"],
        cwd=repo,
        check=True,
        capture_output=True,
        env=env,
    )
    linked = tmp_path / "linked"
    subprocess.run(
        ["git", "worktree", "add", "-b", "feature", str(linked)],
        cwd=repo,
        check=True,
        capture_output=True,
        env=env,
    )

    app = TuiApp(root_path=linked, agent=None, show_hidden=False, fio=None, git=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        text = _renderable_text(panel)
        # 🌴 + feature branch が含まれる。
        assert "\U0001f334" in text
        assert "feature" in text


# ---------------------------------------------------------------------------
# 非 git ディレクトリシナリオ
# ---------------------------------------------------------------------------


async def test_non_git_directory_shows_only_header(tmp_path: Path) -> None:
    """🔵 FR-02: 非 git では `(not a git repo)` のみ・OptionList は display=False。"""
    app = TuiApp(root_path=tmp_path, agent=None, show_hidden=False, fio=None, git=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        text = _renderable_text(panel)
        assert "not a git repo" in text
        option_list = panel.query_one("#git-list", OptionList)
        assert option_list.option_count == 0
        assert option_list.display is False
        # クリック試行に相当する refresh_status / Ctrl+G でも例外が出ない。
        await pilot.press("ctrl+g")
        await pilot.pause()


# ---------------------------------------------------------------------------
# Ctrl+G regression
# ---------------------------------------------------------------------------


async def test_ctrl_g_rebuilds_panel(tmp_path: Path) -> None:
    """🔵 NFR-06: Ctrl+G で OptionList が再構築される (regression)。"""
    repo = _make_repo_with_changes(tmp_path)

    app = TuiApp(root_path=repo, agent=None, show_hidden=False, fio=None, git=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = pilot.app.query_one(GitInfoPanel)
        option_list = panel.query_one("#git-list", OptionList)
        before = option_list.option_count
        assert before >= 2

        # 新しい untracked ファイルを追加 → Ctrl+G → option_count が増える。
        (repo / "c.txt").write_text("new\n", encoding="utf-8")
        await pilot.press("ctrl+g")
        await pilot.pause()

        after = option_list.option_count
        assert after > before


# ---------------------------------------------------------------------------
# Bug regression: directory パスが current_path に入っても crash しない
# ---------------------------------------------------------------------------


async def test_watch_current_path_skips_directory(tmp_path: Path) -> None:
    """🔵 Bug regression: porcelain が untracked dir を返した場合 (＝
    GitInfoPanel 経由など何らかの経路で current_path にディレクトリが
    入った場合) でも、FileViewPane.load_file を呼ばず IsADirectoryError を
    起こさないこと。"""
    repo = _make_repo_with_changes(tmp_path)
    # untracked dir を 1 つ追加 (中身ファイルは展開対象になるが、
    # ここではディレクトリそのものを current_path に渡して挙動を確認する)。
    untracked_dir = repo / "newdir"
    untracked_dir.mkdir()
    (untracked_dir / "x.txt").write_text("x\n", encoding="utf-8")

    app = TuiApp(root_path=repo, agent=None, show_hidden=False, fio=None, git=None)
    async with app.run_test() as pilot:
        await pilot.pause()
        # ディレクトリパスを直接 current_path に設定しても例外が出ない。
        pilot.app.current_path = untracked_dir
        await pilot.pause()
        # FileViewPane の text-area は空のまま (load_file は呼ばれない)。
        pane = pilot.app.query_one(FileViewPane)
        ta = pane.query_one("#text-area", TextArea)
        assert ta.text == ""
