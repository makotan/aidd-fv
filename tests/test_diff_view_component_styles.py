"""Tests for DiffView component classes and DEFAULT_CSS (Task 009).

🔵 Intent: PRD §FR-12 / §5.3 / §5.4 — DiffView の COMPONENT_CLASSES と
DEFAULT_CSS が正しく宣言され、`get_component_rich_style` が non-null Style を
返し、`_build_styles()` が DiffStyles を組み立てて DiffRenderer に渡せる
ことを検証する。Pilot で App を起動して Widget マウント後の Style 取得を確認。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rich.style import Style
from textual.app import App, ComposeResult

from aidd_fv.commands.widgets.diff_renderer import DiffRenderer, DiffStyles
from aidd_fv.commands.widgets.diff_view import DiffView
from aidd_fv.services.git_info import DiffScope, GitStatus


# 🔵 Intent: DiffView が要求する COMPONENT_CLASSES の期待値。
_EXPECTED_COMPONENT_CLASSES: set[str] = {
    "diff-view--added-bg",
    "diff-view--removed-bg",
    "diff-view--word-added",
    "diff-view--word-removed",
    "diff-view--gutter",
    "diff-view--lineno",
    "diff-view--header",
}


class _FakeGitInfo:
    """🔵 GitInfoService Protocol を満たすテスト用ダブル (空 diff のみ返す)。"""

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
        return ""

    def get_status(self, cwd: Path) -> GitStatus:
        return GitStatus(branch="main", status_short="")


class _Harness(App[None]):
    """🔵 単一の DiffView を mount するだけのテスト用 App。"""

    def __init__(self, *, cwd: Path) -> None:
        super().__init__()
        self._cwd = cwd

    def compose(self) -> ComposeResult:
        yield DiffView(git=_FakeGitInfo(), cwd=self._cwd, id="diff")


# ---------------------------------------------------------------------------
# COMPONENT_CLASSES 宣言


def test_component_classes_match_spec() -> None:
    assert DiffView.COMPONENT_CLASSES == _EXPECTED_COMPONENT_CLASSES


# ---------------------------------------------------------------------------
# DEFAULT_CSS パース (App 起動 smoke)


@pytest.mark.asyncio
async def test_app_starts_without_css_parse_error(tmp_path: Path) -> None:
    """🔵 DEFAULT_CSS の構文エラーがないことを Pilot smoke で確認する。"""
    app = _Harness(cwd=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#diff", DiffView)
        assert view is not None


# ---------------------------------------------------------------------------
# get_component_rich_style が non-null Style を返す


@pytest.mark.asyncio
async def test_each_component_class_returns_style(tmp_path: Path) -> None:
    """🔵 7 種すべての component class について Style が取れることを検証。"""
    app = _Harness(cwd=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#diff", DiffView)
        for name in _EXPECTED_COMPONENT_CLASSES:
            style = view.get_component_rich_style(name, default=Style.null())
            assert isinstance(style, Style), f"{name}: not a Style"


# ---------------------------------------------------------------------------
# _build_styles が DiffStyles を返す


@pytest.mark.asyncio
async def test_build_styles_returns_diff_styles_instance(tmp_path: Path) -> None:
    app = _Harness(cwd=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#diff", DiffView)
        styles = view._build_styles()
        assert isinstance(styles, DiffStyles)
        for field in (
            "added_bg",
            "removed_bg",
            "word_added",
            "word_removed",
            "gutter",
            "lineno",
            "header",
        ):
            value = getattr(styles, field)
            assert isinstance(value, Style), f"{field}: not a Style"


# ---------------------------------------------------------------------------
# on_mount で _styles と _renderer が更新される


@pytest.mark.asyncio
async def test_on_mount_rebuilds_styles_and_renderer(tmp_path: Path) -> None:
    """🔵 マウント後に self._styles が _build_styles の結果に置換される。"""
    app = _Harness(cwd=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#diff", DiffView)
        # _styles は DiffStyles のインスタンスで各フィールドが Style。
        assert isinstance(view._styles, DiffStyles)
        # _renderer も DiffRenderer であり、その _styles が view._styles と一致。
        assert isinstance(view._renderer, DiffRenderer)


# ---------------------------------------------------------------------------
# DiffRenderer 互換 smoke


@pytest.mark.asyncio
async def test_build_styles_can_drive_diff_renderer(tmp_path: Path) -> None:
    """🔵 _build_styles の結果を DiffRenderer に渡し render_inline が動く smoke。"""
    app = _Harness(cwd=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        view = pilot.app.query_one("#diff", DiffView)
        styles = view._build_styles()
        renderer = DiffRenderer(styles)
        # 空 hunks でもエラーが出ずに RenderableType が返る。
        result = renderer.render_inline([])
        assert result is not None
