"""Tests for DiffView Widget skeleton (Task 006).

🔵 Intent: PRD §FR-06 / §FR-07 / §FR-10 / §5.3 — DiffView の compose, reactive
(mode/scope), show_diff, refresh_diff, フォールバック表示 (非 git / 空 / バイナリ)
を単体テストする。FakeGitInfo / FakeRenderer を使い、Textual App 起動なしで
ロジックを検証する。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.services.diff_parser import DiffHunk, parse_diff_to_pairs
from aidd_fv.services.git_info import DiffScope, GitStatus, NotAGitRepoError


class FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル。

    DiffView は `get_diff(cwd, path, *, scope=...)` を呼ぶため、scope keyword を
    受け取れる必要がある。
    """

    def __init__(
        self,
        *,
        is_repo: bool = True,
        diff: str = "",
        raise_not_git: bool = False,
    ) -> None:
        self._is_repo = is_repo
        self._diff = diff
        self._raise_not_git = raise_not_git
        self.get_diff_calls: list[dict[str, Any]] = []

    def is_git_repo(self, cwd: Path) -> bool:
        return self._is_repo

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
        if self._raise_not_git:
            raise NotAGitRepoError(str(cwd))
        return self._diff

    def get_status(self, cwd: Path) -> GitStatus:
        return GitStatus(branch="main", status_short="")


class FakeRenderer:
    """🔵 DiffRenderer 互換のテスト用ダブル。call 回数と引数を記録する。"""

    def __init__(self) -> None:
        self.render_inline_calls: list[list[DiffHunk]] = []
        self.render_side_by_side_calls: list[tuple[list[DiffHunk], int]] = []

    def render_inline(self, hunks: list[DiffHunk]) -> str:
        self.render_inline_calls.append(list(hunks))
        return f"INLINE:{len(hunks)}"

    def render_side_by_side(self, hunks: list[DiffHunk], width: int) -> str:
        self.render_side_by_side_calls.append((list(hunks), width))
        return f"SBS:{len(hunks)}:{width}"


_SAMPLE_DIFF = (
    "diff --git a/a.txt b/a.txt\n"
    "index 1..2 100644\n"
    "--- a/a.txt\n"
    "+++ b/a.txt\n"
    "@@ -1 +1 @@\n"
    "-hello\n"
    "+hello world\n"
)


def _make_view(
    *,
    git: FakeGitInfo,
    renderer: FakeRenderer | None = None,
    cwd: Path | None = None,
) -> DiffView:
    """🟡 Intent: テスト用に DiffView を生成するヘルパ。cwd 既定は ``.``。"""
    return DiffView(
        git=git,
        cwd=cwd if cwd is not None else Path("."),
        renderer=renderer,
    )


# ---------------------------------------------------------------------------
# 初期状態


def test_initial_state_defaults_match_spec() -> None:
    git = FakeGitInfo()
    view = _make_view(git=git, renderer=FakeRenderer())
    assert view.mode == "side_by_side"
    assert view.scope == "head"
    # _path はまだ未設定。
    assert view._path is None


# ---------------------------------------------------------------------------
# show_diff


def test_show_diff_calls_get_diff_with_head_scope(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"

    view.show_diff(target)

    assert len(git.get_diff_calls) == 1
    call = git.get_diff_calls[0]
    assert call["cwd"] == tmp_path
    assert call["path"] == target
    assert call["scope"] == "head"
    # 既定 mode=side_by_side のため side_by_side が呼ばれる。
    assert len(renderer.render_side_by_side_calls) == 1


# ---------------------------------------------------------------------------
# scope reactive


def test_scope_change_invalidates_cache_and_recalls_get_diff(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    assert len(git.get_diff_calls) == 1

    view.scope = "staged"

    # scope 変更で再 fetch される。
    assert len(git.get_diff_calls) == 2
    assert git.get_diff_calls[-1]["scope"] == "staged"


# ---------------------------------------------------------------------------
# mode reactive (キャッシュ利用)


def test_mode_change_uses_cached_hunks_no_git_recall(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    calls_before = len(git.get_diff_calls)
    sbs_before = len(renderer.render_side_by_side_calls)

    view.mode = "inline"

    # mode 変更で git は再呼出されない。
    assert len(git.get_diff_calls) == calls_before
    # render_inline が新しく呼ばれる。
    assert len(renderer.render_inline_calls) == 1
    # side_by_side は増えない。
    assert len(renderer.render_side_by_side_calls) == sbs_before


# ---------------------------------------------------------------------------
# フォールバック: 非 git


def test_not_a_git_repo_renders_message(tmp_path: Path) -> None:
    git = FakeGitInfo(raise_not_git=True)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"

    view.show_diff(target)

    assert view._last_renderable == "Not a git repository"
    # renderer は呼ばれない。
    assert renderer.render_inline_calls == []
    assert renderer.render_side_by_side_calls == []


# ---------------------------------------------------------------------------
# フォールバック: 空 diff


def test_empty_diff_renders_no_changes(tmp_path: Path) -> None:
    git = FakeGitInfo(diff="")
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"

    view.show_diff(target)

    assert view._last_renderable == "No changes"
    assert renderer.render_inline_calls == []
    assert renderer.render_side_by_side_calls == []


# ---------------------------------------------------------------------------
# フォールバック: バイナリ


def test_binary_diff_renders_binary_file(tmp_path: Path) -> None:
    git = FakeGitInfo(diff="Binary files a/img.png and b/img.png differ\n")
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "img.png"

    view.show_diff(target)

    assert view._last_renderable == "Binary file"
    assert renderer.render_inline_calls == []
    assert renderer.render_side_by_side_calls == []


# ---------------------------------------------------------------------------
# refresh_diff: _path is None のとき no-op


def test_refresh_diff_noop_when_no_path() -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer)

    view.refresh_diff()

    assert git.get_diff_calls == []
    assert renderer.render_inline_calls == []
    assert renderer.render_side_by_side_calls == []


# ---------------------------------------------------------------------------
# refresh_diff: parse 結果が hunks としてキャッシュされる


def test_show_diff_caches_parsed_hunks(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"

    view.show_diff(target)

    expected_hunks = parse_diff_to_pairs(_SAMPLE_DIFF)
    assert view._hunks_cache == expected_hunks


# ---------------------------------------------------------------------------
# default renderer (renderer=None) 構築


def test_default_renderer_is_constructed_when_none(tmp_path: Path) -> None:
    """renderer=None でも DiffView が落ちずに生成できる。"""
    git = FakeGitInfo(diff="")
    view = DiffView(git=git, cwd=tmp_path, renderer=None)
    target = tmp_path / "a.txt"

    # 空 diff なので renderer 経路に入らないが、生成自体が成功すれば良い。
    view.show_diff(target)
    assert view._last_renderable == "No changes"


# ---------------------------------------------------------------------------
# width フォールバック


def test_render_side_by_side_width_fallback(tmp_path: Path) -> None:
    """size.width が 0 のとき width=120 でフォールバックされる。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)

    assert len(renderer.render_side_by_side_calls) == 1
    _, width = renderer.render_side_by_side_calls[0]
    assert width == 120


@pytest.mark.parametrize("scope_value", ["unstaged", "staged", "head"])
def test_show_diff_passes_current_scope(tmp_path: Path, scope_value: str) -> None:
    git = FakeGitInfo(diff="")
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    # 直接 scope を設定した後に show_diff (watch_scope は path None なので no-op)。
    view.scope = scope_value  # type: ignore[assignment]
    target = tmp_path / "a.txt"

    view.show_diff(target)

    assert git.get_diff_calls[-1]["scope"] == scope_value
