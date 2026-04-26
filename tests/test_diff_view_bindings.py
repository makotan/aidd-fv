"""Tests for DiffView BINDINGS と action 実装 (Task 007).

🔵 Intent: PRD §FR-06 / §FR-07 — `s` でモードトグル / `i` で inline 固定 /
`1`/`2`/`3` で scope 切替を Pilot で検証。direct action 呼出 (action_set_scope)
の不正値ガード、non-focused 時の bypass、action 経由で refresh_diff が走る
ことの検証も含む。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Footer, Static

from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.services.diff_parser import DiffHunk
from aidd_fv.services.git_info import DiffScope, GitStatus


_SAMPLE_DIFF = (
    "diff --git a/a.txt b/a.txt\n"
    "index 1..2 100644\n"
    "--- a/a.txt\n"
    "+++ b/a.txt\n"
    "@@ -1 +1 @@\n"
    "-hello\n"
    "+hello world\n"
)


class FakeGitInfo:
    """🔵 GitInfoService 互換のテスト用ダブル。"""

    def __init__(self, *, diff: str = _SAMPLE_DIFF) -> None:
        self._diff = diff
        self.get_diff_calls: list[dict[str, Any]] = []

    def is_git_repo(self, cwd: Path) -> bool:
        return True

    def get_branch(self, cwd: Path) -> str:
        return "main"

    def get_status_short(self, cwd: Path) -> str:
        return ""

    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str:
        self.get_diff_calls.append({"cwd": cwd, "path": path, "scope": scope})
        return self._diff

    def get_status(self, cwd: Path) -> GitStatus:
        return GitStatus(branch="main", status_short="")


class FakeRenderer:
    """🔵 DiffRenderer 互換のテスト用ダブル。"""

    def __init__(self) -> None:
        self.render_inline_calls: list[list[DiffHunk]] = []
        self.render_side_by_side_calls: list[tuple[list[DiffHunk], int]] = []

    def render_inline(self, hunks: list[DiffHunk]) -> str:
        self.render_inline_calls.append(list(hunks))
        return f"INLINE:{len(hunks)}"

    def render_side_by_side(self, hunks: list[DiffHunk], width: int) -> str:
        self.render_side_by_side_calls.append((list(hunks), width))
        return f"SBS:{len(hunks)}:{width}"


class _DiffApp(App[None]):
    """🔵 DiffView を含む最小 Test App (Pilot 用)。"""

    def __init__(
        self,
        *,
        git: FakeGitInfo,
        cwd: Path,
        renderer: FakeRenderer | None = None,
        target: Path | None = None,
    ) -> None:
        super().__init__()
        self._git = git
        self._cwd = cwd
        self._renderer = renderer
        self._target = target

    def compose(self) -> ComposeResult:
        yield DiffView(
            git=self._git,
            cwd=self._cwd,
            renderer=self._renderer,
            id="diff-view",
        )
        yield Static("decoy", id="decoy")
        yield Footer()

    def on_mount(self) -> None:
        if self._target is not None:
            view = self.query_one("#diff-view", DiffView)
            view.show_diff(self._target)


# ---------------------------------------------------------------------------
# `s` キー: mode トグル


@pytest.mark.asyncio
async def test_s_key_toggles_mode(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    git = FakeGitInfo()
    renderer = FakeRenderer()
    app = _DiffApp(git=git, cwd=tmp_path, renderer=renderer, target=target)
    async with app.run_test() as pilot:
        diff_view = pilot.app.query_one("#diff-view", DiffView)
        diff_view.focus()
        await pilot.pause()
        assert diff_view.mode == "side_by_side"

        await pilot.press("s")
        assert diff_view.mode == "inline"

        await pilot.press("s")
        assert diff_view.mode == "side_by_side"


# ---------------------------------------------------------------------------
# `i` キー: inline 固定


@pytest.mark.asyncio
async def test_i_key_sets_inline(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    git = FakeGitInfo()
    renderer = FakeRenderer()
    app = _DiffApp(git=git, cwd=tmp_path, renderer=renderer, target=target)
    async with app.run_test() as pilot:
        diff_view = pilot.app.query_one("#diff-view", DiffView)
        diff_view.focus()
        await pilot.pause()

        await pilot.press("i")
        assert diff_view.mode == "inline"

        # 既に inline でも raise しない (再代入は no-op)
        await pilot.press("i")
        assert diff_view.mode == "inline"


# ---------------------------------------------------------------------------
# `1`/`2`/`3` キー: scope 切替


@pytest.mark.asyncio
async def test_digit_keys_set_scope(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    git = FakeGitInfo()
    renderer = FakeRenderer()
    app = _DiffApp(git=git, cwd=tmp_path, renderer=renderer, target=target)
    async with app.run_test() as pilot:
        diff_view = pilot.app.query_one("#diff-view", DiffView)
        diff_view.focus()
        await pilot.pause()

        await pilot.press("1")
        assert diff_view.scope == "unstaged"

        await pilot.press("2")
        assert diff_view.scope == "staged"

        await pilot.press("3")
        assert diff_view.scope == "head"


# ---------------------------------------------------------------------------
# non-focused のとき key は反応しない


@pytest.mark.asyncio
async def test_non_focused_diff_view_ignores_keys(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    git = FakeGitInfo()
    renderer = FakeRenderer()
    app = _DiffApp(git=git, cwd=tmp_path, renderer=renderer, target=target)
    async with app.run_test() as pilot:
        diff_view = pilot.app.query_one("#diff-view", DiffView)
        # 別 widget に focus を当てる。
        decoy = pilot.app.query_one("#decoy", Static)
        decoy.can_focus = True
        decoy.focus()
        await pilot.pause()

        before_scope = diff_view.scope
        await pilot.press("1")
        # DiffView は focus されていないので scope は変わらない。
        assert diff_view.scope == before_scope


# ---------------------------------------------------------------------------
# action_set_scope: 不正値ガード


def test_action_set_scope_rejects_invalid_value(tmp_path: Path) -> None:
    git = FakeGitInfo()
    renderer = FakeRenderer()
    view = DiffView(git=git, cwd=tmp_path, renderer=renderer)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    before = view.scope

    # raise せず scope も変わらない。
    view.action_set_scope("invalid")
    assert view.scope == before


def test_action_set_scope_accepts_valid_values(tmp_path: Path) -> None:
    git = FakeGitInfo()
    renderer = FakeRenderer()
    view = DiffView(git=git, cwd=tmp_path, renderer=renderer)
    target = tmp_path / "a.txt"
    view.show_diff(target)

    view.action_set_scope("unstaged")
    assert view.scope == "unstaged"
    view.action_set_scope("staged")
    assert view.scope == "staged"
    view.action_set_scope("head")
    assert view.scope == "head"


# ---------------------------------------------------------------------------
# action 後に refresh_diff 経由で render が走る


def test_action_toggle_mode_triggers_refresh_render(tmp_path: Path) -> None:
    git = FakeGitInfo()
    renderer = FakeRenderer()
    view = DiffView(git=git, cwd=tmp_path, renderer=renderer)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    sbs_before = len(renderer.render_side_by_side_calls)
    inline_before = len(renderer.render_inline_calls)

    view.action_toggle_mode()

    # 側_by_side → inline に切り替わったので render_inline が呼ばれる。
    assert len(renderer.render_inline_calls) == inline_before + 1
    assert len(renderer.render_side_by_side_calls) == sbs_before


def test_action_set_inline_triggers_render(tmp_path: Path) -> None:
    git = FakeGitInfo()
    renderer = FakeRenderer()
    view = DiffView(git=git, cwd=tmp_path, renderer=renderer)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    inline_before = len(renderer.render_inline_calls)

    view.action_set_inline()
    assert view.mode == "inline"
    assert len(renderer.render_inline_calls) == inline_before + 1


def test_action_set_scope_triggers_get_diff(tmp_path: Path) -> None:
    git = FakeGitInfo()
    renderer = FakeRenderer()
    view = DiffView(git=git, cwd=tmp_path, renderer=renderer)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    calls_before = len(git.get_diff_calls)

    view.action_set_scope("unstaged")
    # scope が変わる → cache invalidate → get_diff 再呼出。
    assert len(git.get_diff_calls) == calls_before + 1
    assert git.get_diff_calls[-1]["scope"] == "unstaged"
