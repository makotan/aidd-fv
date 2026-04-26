"""TASK-011: DiffView E2E with real git fixture.

🔵 Intent: PRD §FR-06 / §FR-07 / §FR-08 / §FR-09 — 実 git fixture
(``tmp_git_repo``) を使って TuiApp 起動 → ファイル選択 → Diff タブ切替 →
mode (s/i) / scope (1/2/3) キー操作の挙動を E2E 検証する。

`tests/test_vscode_like_file_view_e2e.py` の構成 (TuiApp.run_test + Pilot)
を踏襲する。terminal size を Pilot から動的に変えるのは API 制約があるため、
NFR-009 (狭幅 fallback) は ``DiffView.NARROW_THRESHOLD`` を monkeypatch して
擬似的に "狭幅扱い" を再現する。
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from rich.console import Console, Group
from rich.text import Text
from textual.widgets import TabbedContent

from aidd_fv.commands.tui_app import TuiApp
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.commands.widgets.file_view_pane import FileViewPane


def _git_env() -> dict[str, str]:
    """🔵 グローバル / システム設定の影響を排除し、author/committer を固定する."""
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _run_git(cwd: Path, args: list[str]) -> None:
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        env=_git_env(),
    )


@pytest.fixture
def isolated_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """🔵 XDG_CONFIG_HOME を tmp_path/xdg に隔離し、config.yaml の影響を排除."""
    xdg = tmp_path / "xdg"
    xdg.mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    return xdg


def _capture_plain(renderable: object, width: int = 200) -> str:
    """🔵 Console.record で Group/Text/RenderableType を文字列化する."""
    console = Console(record=True, width=width, force_terminal=False)
    console.print(renderable)
    return console.export_text()


async def _activate_diff_tab(pilot, target: Path) -> tuple[FileViewPane, DiffView]:
    """🔵 ファイル load → Diff タブを active にし pane / DiffView を返すヘルパ."""
    pane = pilot.app.query_one(FileViewPane)
    pane.load_file(target)
    await pilot.pause()
    tabs = pane.query_one("#tabs", TabbedContent)
    tabs.active = "diff-tab"
    await pilot.pause()
    view = pane.query_one("#diff-view", DiffView)
    view.focus()
    await pilot.pause()
    return pane, view


# ---------------------------------------------------------------------------
# Wide terminal: side-by-side render shows the modified content.


async def test_diff_tab_shows_side_by_side_on_wide_terminal(
    isolated_xdg: Path, tmp_git_repo: Path
) -> None:
    """🔵 PRD §FR-06: 広い terminal (size=(240, 40)) で Diff タブを開くと
    side-by-side render が選ばれ、追加行 ``print('world')`` が描画される。

    NOTE: TuiApp は tree pane / right pane を含むため、app size=240 でも
    DiffView の実 width は 130 程度。NARROW_THRESHOLD=100 を上回る幅を
    確保するため Pilot size を広めに取る。
    """
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test(size=(240, 40)) as pilot:
        await pilot.pause()
        _, view = await _activate_diff_tab(pilot, target)

        # Diff タブが active であること。
        pane = pilot.app.query_one(FileViewPane)
        tabs = pane.query_one("#tabs", TabbedContent)
        assert tabs.active == "diff-tab"

        # render 結果は Group(header, body)。
        last = view._last_renderable
        assert isinstance(last, Group), f"expected Group, got {type(last)!r}"
        renderables = list(last.renderables)
        assert isinstance(renderables[0], Text)
        header_plain = renderables[0].plain
        # 既定 mode=side_by_side, 既定 scope=head (HEAD と worktree 比較)。
        # `*` は付かない (NARROW_THRESHOLD=100, width=160)。
        assert "Side-by-side" in header_plain
        assert "*" not in header_plain
        assert "HEAD" in header_plain
        assert "hello.py" in header_plain

        # body に追加行 `print('world')` が含まれること (text として見える)。
        body_text = _capture_plain(renderables[1], width=200)
        assert "print('world')" in body_text


# ---------------------------------------------------------------------------
# Scope switching: 1/2/3 keys


async def test_diff_tab_scope_switching(isolated_xdg: Path, tmp_git_repo: Path) -> None:
    """🔵 PRD §FR-07: `1`/`2`/`3` で scope=unstaged/staged/head を切替し、
    実 git の出力に応じて表示が変わる。
    """
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test(size=(240, 40)) as pilot:
        await pilot.pause()
        _, view = await _activate_diff_tab(pilot, target)

        # 初期 scope は head。
        assert view.scope == "head"

        # `1` → unstaged: tmp_git_repo は未コミット変更を持つので
        # unstaged diff に `print('world')` が出る。
        await pilot.press("1")
        await pilot.pause()
        assert view.scope == "unstaged"
        body_unstaged = _capture_plain(view._last_renderable, width=200)
        assert "print('world')" in body_unstaged

        # `2` → staged: staged 変更は無いので "No changes" にフォールバック。
        await pilot.press("2")
        await pilot.pause()
        assert view.scope == "staged"
        # フォールバック表示は plain str で _last_renderable に格納される。
        assert view._last_renderable == "No changes"

        # `3` → head: HEAD 比較なので unstaged と同じ内容が見える。
        await pilot.press("3")
        await pilot.pause()
        assert view.scope == "head"
        body_head = _capture_plain(view._last_renderable, width=200)
        assert "print('world')" in body_head


# ---------------------------------------------------------------------------
# Mode toggle: s / i keys


async def test_diff_tab_mode_toggle(isolated_xdg: Path, tmp_git_repo: Path) -> None:
    """🔵 PRD §FR-06: `s` で mode をトグル、`i` で inline 固定."""
    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test(size=(240, 40)) as pilot:
        await pilot.pause()
        _, view = await _activate_diff_tab(pilot, target)

        # 初期 mode=side_by_side。
        assert view.mode == "side_by_side"

        # `s` → inline。ヘッダが [Inline] になる。
        await pilot.press("s")
        await pilot.pause()
        assert view.mode == "inline"
        last = view._last_renderable
        assert isinstance(last, Group)
        head = list(last.renderables)[0]
        assert isinstance(head, Text)
        assert "[Inline]" in head.plain
        assert "*" not in head.plain

        # `s` でもう 1 回トグル → side_by_side に戻る。
        await pilot.press("s")
        await pilot.pause()
        assert view.mode == "side_by_side"
        head2 = list(view._last_renderable.renderables)[0]
        assert "[Side-by-side]" in head2.plain

        # `i` → inline 固定。
        await pilot.press("i")
        await pilot.pause()
        assert view.mode == "inline"

        # `i` を続けて押しても inline のまま。
        await pilot.press("i")
        await pilot.pause()
        assert view.mode == "inline"


# ---------------------------------------------------------------------------
# Narrow terminal forces inline (NARROW_THRESHOLD monkeypatch)


async def test_diff_tab_narrow_terminal_forces_inline(
    isolated_xdg: Path,
    tmp_git_repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """🔵 PRD §FR-09: NARROW_THRESHOLD を monkeypatch で 1000 に上げ
    `width < threshold` を擬似再現。mode=side_by_side のまま、ヘッダに
    `[Side-by-side*]` が出て render は inline 経路に落ちる。
    """
    # Pilot size より十分大きい threshold を設定 → 強制 inline 扱い。
    monkeypatch.setattr(DiffView, "NARROW_THRESHOLD", 1000)

    target = tmp_git_repo / "hello.py"
    app = TuiApp(root_path=tmp_git_repo, agent=None, show_hidden=False)
    async with app.run_test(size=(240, 40)) as pilot:
        await pilot.pause()
        _, view = await _activate_diff_tab(pilot, target)

        # mode reactive 自体は side_by_side のまま (PRD §FR-09)。
        assert view.mode == "side_by_side"

        # ヘッダに `*` 付きラベルが入る。
        last = view._last_renderable
        assert isinstance(last, Group), f"expected Group, got {type(last)!r}"
        head = list(last.renderables)[0]
        assert isinstance(head, Text)
        assert "[Side-by-side*]" in head.plain

        # body は inline 経路で出ているので 1 カラム的な構造になる。
        # (副次的検証として diff の追加行が見えることを確認するに留める。
        # SBS との列差は文字列キャプチャでは判別困難なため、forced flag を
        # ヘッダで担保する。)
        body_text = _capture_plain(list(last.renderables)[1], width=200)
        assert "print('world')" in body_text
