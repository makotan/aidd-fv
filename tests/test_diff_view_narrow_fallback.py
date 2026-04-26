"""Tests for DiffView 狭幅 fallback と on_resize、ヘッダ生成 (Task 008).

🔵 Intent: PRD §FR-09 / §FR-11 — `self.size.width < NARROW_THRESHOLD` 時に
`mode` reactive を変えずに inline render を強制する。`on_resize` で再評価。
ヘッダ `[Side-by-side*] [HEAD] path/to/file.py` を render 結果先頭に出す
(`*` は強制 inline 中フラグ)。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from rich.console import Group
from rich.text import Text
from textual import events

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
    """🔵 GitInfoService Protocol 互換のダブル。"""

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
    """🔵 DiffRenderer 互換のダブル。call 回数と引数を記録する。"""

    def __init__(self) -> None:
        self.render_inline_calls: list[list[DiffHunk]] = []
        self.render_side_by_side_calls: list[tuple[list[DiffHunk], int]] = []

    def render_inline(self, hunks: list[DiffHunk]) -> str:
        self.render_inline_calls.append(list(hunks))
        return f"INLINE:{len(hunks)}"

    def render_side_by_side(self, hunks: list[DiffHunk], width: int) -> str:
        self.render_side_by_side_calls.append((list(hunks), width))
        return f"SBS:{len(hunks)}:{width}"


def _make_view(
    *,
    git: FakeGitInfo,
    renderer: FakeRenderer | None = None,
    cwd: Path | None = None,
) -> DiffView:
    return DiffView(
        git=git,
        cwd=cwd if cwd is not None else Path("."),
        renderer=renderer,
    )


# ---------------------------------------------------------------------------
# _effective_mode


def test_effective_mode_wide_keeps_side_by_side(tmp_path: Path) -> None:
    """width=120 (>= NARROW_THRESHOLD) では mode=side_by_side が維持される。"""
    git = FakeGitInfo()
    view = _make_view(git=git, renderer=FakeRenderer(), cwd=tmp_path)
    assert view.mode == "side_by_side"
    assert view._effective_mode(120) == "side_by_side"


def test_effective_mode_narrow_forces_inline(tmp_path: Path) -> None:
    """width=80 (< NARROW_THRESHOLD) では強制 inline。"""
    git = FakeGitInfo()
    view = _make_view(git=git, renderer=FakeRenderer(), cwd=tmp_path)
    assert view.mode == "side_by_side"
    assert view._effective_mode(80) == "inline"


def test_effective_mode_narrow_inline_stays_inline(tmp_path: Path) -> None:
    """元から inline なら width<threshold でも inline のまま。"""
    git = FakeGitInfo()
    view = _make_view(git=git, renderer=FakeRenderer(), cwd=tmp_path)
    view.mode = "inline"
    assert view._effective_mode(80) == "inline"


def test_narrow_threshold_classvar_value(tmp_path: Path) -> None:
    """NARROW_THRESHOLD は仕様通り 100 とする。"""
    assert DiffView.NARROW_THRESHOLD == 100


# ---------------------------------------------------------------------------
# _build_header


def test_build_header_relative_path_side_by_side(tmp_path: Path) -> None:
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    view._path = Path("/repo/foo.py")
    view.scope = "head"

    header = view._build_header("side_by_side", forced=False)

    assert isinstance(header, Text)
    assert header.plain == "[Side-by-side] [HEAD] foo.py"


def test_build_header_forced_appends_asterisk(tmp_path: Path) -> None:
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    view._path = Path("/repo/src/x.py")
    view.scope = "head"

    header = view._build_header("inline", forced=True)

    # forced=True のときに mode label に `*` を付ける (forced は元 mode が
    # side_by_side だったが effective が inline に落とされた状態)。
    assert header.plain == "[Side-by-side*] [HEAD] src/x.py"


def test_build_header_inline_no_force(tmp_path: Path) -> None:
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    view._path = Path("/repo/src/x.py")
    view.scope = "unstaged"

    header = view._build_header("inline", forced=False)

    assert header.plain == "[Inline] [Unstaged] src/x.py"


def test_build_header_staged_scope(tmp_path: Path) -> None:
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    view._path = Path("/repo/foo.py")
    view.scope = "staged"

    header = view._build_header("side_by_side", forced=False)

    assert header.plain == "[Side-by-side] [Staged] foo.py"


def test_build_header_path_outside_cwd_uses_absolute(tmp_path: Path) -> None:
    """path が cwd の外側のときは絶対 path をそのまま表示する。"""
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    outside = Path("/other/place.py")
    view._path = outside
    view.scope = "head"

    header = view._build_header("side_by_side", forced=False)

    assert header.plain == "[Side-by-side] [HEAD] /other/place.py"


# ---------------------------------------------------------------------------
# _render_renderable: 強制 inline と非強制


def test_render_renderable_wide_uses_side_by_side(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    # show_diff 内で render_side_by_side が呼ばれた前提だが、念のため direct 検証。
    sbs_before = len(renderer.render_side_by_side_calls)
    inline_before = len(renderer.render_inline_calls)
    assert view._hunks_cache is not None

    out = view._render_renderable(view._hunks_cache, width=120)

    assert isinstance(out, Group)
    assert len(renderer.render_side_by_side_calls) == sbs_before + 1
    assert len(renderer.render_inline_calls) == inline_before
    _, width = renderer.render_side_by_side_calls[-1]
    assert width == 120


def test_render_renderable_narrow_forces_inline_with_marker(tmp_path: Path) -> None:
    """width<NARROW_THRESHOLD で mode=side_by_side のとき render_inline が
    呼ばれ、ヘッダ `*` が付与される。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    inline_before = len(renderer.render_inline_calls)
    assert view._hunks_cache is not None

    out = view._render_renderable(view._hunks_cache, width=80)

    # render_inline が呼ばれた。
    assert len(renderer.render_inline_calls) == inline_before + 1
    # Group の先頭は ヘッダ Text で、`*` が含まれる。
    assert isinstance(out, Group)
    renderables = list(out.renderables)
    assert isinstance(renderables[0], Text)
    assert "Side-by-side*" in renderables[0].plain


def test_render_renderable_narrow_inline_no_marker(tmp_path: Path) -> None:
    """元から mode=inline のときは width<NARROW_THRESHOLD でも `*` 無し。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    view.mode = "inline"
    target = tmp_path / "a.txt"
    view.show_diff(target)
    inline_before = len(renderer.render_inline_calls)
    assert view._hunks_cache is not None

    out = view._render_renderable(view._hunks_cache, width=80)

    assert len(renderer.render_inline_calls) == inline_before + 1
    assert isinstance(out, Group)
    renderables = list(out.renderables)
    assert isinstance(renderables[0], Text)
    plain = renderables[0].plain
    assert "Inline" in plain
    assert "*" not in plain


# ---------------------------------------------------------------------------
# refresh_diff via _render_renderable: ヘッダが先頭に出る


def test_refresh_diff_renders_header_first(tmp_path: Path) -> None:
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"

    view.show_diff(target)

    last = view._last_renderable
    assert isinstance(last, Group)
    head = list(last.renderables)[0]
    assert isinstance(head, Text)
    # cwd=tmp_path 内の a.txt なのでヘッダに "a.txt" が出る。
    assert "a.txt" in head.plain
    # 既定 mode=side_by_side, width フォールバック=120 なので `*` 無し。
    assert "*" not in head.plain
    assert "Side-by-side" in head.plain
    assert "HEAD" in head.plain


# ---------------------------------------------------------------------------
# on_resize


def test_on_resize_calls_refresh_diff(tmp_path: Path) -> None:
    """on_resize 経由で refresh_diff が呼ばれる (renderer 呼出が増える)。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    sbs_before = len(renderer.render_side_by_side_calls)

    # Resize イベントを direct dispatch (Pilot 不要)。
    from textual.geometry import Size

    event = events.Resize(
        size=Size(120, 30),
        virtual_size=Size(120, 30),
        container_size=Size(120, 30),
    )
    view.on_resize(event)

    assert len(renderer.render_side_by_side_calls) == sbs_before + 1


def test_on_resize_noop_when_no_path(tmp_path: Path) -> None:
    """_path 未設定なら on_resize は no-op (refresh_diff の早期 return)。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)

    from textual.geometry import Size

    event = events.Resize(
        size=Size(80, 20),
        virtual_size=Size(80, 20),
        container_size=Size(80, 20),
    )
    view.on_resize(event)

    assert renderer.render_inline_calls == []
    assert renderer.render_side_by_side_calls == []


# ---------------------------------------------------------------------------
# forced flag に基づくヘッダ反映 (E2E 的経路)


def test_render_renderable_forced_header_in_group(tmp_path: Path) -> None:
    """mode=side_by_side & width<100 → forced=True がヘッダに反映される。"""
    git = FakeGitInfo(diff=_SAMPLE_DIFF)
    renderer = FakeRenderer()
    view = _make_view(git=git, renderer=renderer, cwd=tmp_path)
    target = tmp_path / "a.txt"
    view.show_diff(target)
    assert view._hunks_cache is not None

    out = view._render_renderable(view._hunks_cache, width=99)

    assert isinstance(out, Group)
    head = list(out.renderables)[0]
    assert isinstance(head, Text)
    assert "[Side-by-side*]" in head.plain


# ---------------------------------------------------------------------------
# scope パラメトリック


@pytest.mark.parametrize(
    "scope_value,label",
    [("unstaged", "Unstaged"), ("staged", "Staged"), ("head", "HEAD")],
)
def test_build_header_scope_labels(
    tmp_path: Path,
    scope_value: str,
    label: str,
) -> None:
    git = FakeGitInfo()
    cwd = Path("/repo")
    view = DiffView(git=git, cwd=cwd, renderer=FakeRenderer())
    view._path = Path("/repo/foo.py")
    view.scope = scope_value  # type: ignore[assignment]

    header = view._build_header("inline", forced=False)

    assert f"[{label}]" in header.plain
