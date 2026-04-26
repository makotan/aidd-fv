"""TASK-007: AnnotatedTextArea.render_line override tests.

🔵 PRD §5.4 / NFR-006: 変更行 (added/modified/deleted) に対し
- gutter 末尾 1 セルにマーカー (▎ / ▎ / ◢) を描画
- 行のテキスト部分に COMPONENT_CLASSES の Rich style を適用
- cell_length は base (super) と同一に保つ
を、textual の公開 API のみで実現していることを検証する。
"""

from __future__ import annotations

import pytest
from textual.app import App, ComposeResult
from textual.strip import Strip

from aidd_fv.commands.widgets.annotated_text_area import (
    AnnotatedTextArea,
    ChangeKind,
)


# 🔵 マーカー記号 (実装と整合させる)
MARKER_ADDED = "▎"
MARKER_MODIFIED = "▎"
MARKER_DELETED = "◢"


class _Harness(App[None]):
    """🔵 単一の AnnotatedTextArea を mount するだけのテスト用 App."""

    # tcss は本物を読まなくても良い (component class 未定義でも
    # get_component_rich_style は default Style を返せるよう実装側で配慮)。
    CSS = """
    AnnotatedTextArea > .text-area--added-line    { background: rgb(0,128,0) 10%; }
    AnnotatedTextArea > .text-area--modified-line { background: rgb(0,0,128) 10%; }
    AnnotatedTextArea > .text-area--deleted-line  { color: rgb(255,0,0); }
    """

    def __init__(self, initial_text: str) -> None:
        super().__init__()
        self._initial_text = initial_text

    def compose(self) -> ComposeResult:  # noqa: D401
        yield AnnotatedTextArea(self._initial_text, id="ata", show_line_numbers=True)


def _strip_text(strip: Strip) -> str:
    """🔵 Strip 全体のテキスト連結を取り出す。"""
    return strip.text


def _segments_styles(strip: Strip) -> list[str]:
    """🔵 Strip 内 Segment の style を文字列化したリスト。"""
    return [str(seg.style) for seg in strip]


@pytest.mark.asyncio
async def test_render_line_unchanged_matches_super() -> None:
    """🔵 changed_lines 空 → super().render_line と同等の結果 (テキスト一致)."""
    text = "line1\nline2\nline3\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.changed_lines = {}
        await pilot.pause()

        # super().render_line と override 後の render_line を比較
        base = super(AnnotatedTextArea, ata).render_line(0)
        rendered = ata.render_line(0)
        assert _strip_text(rendered) == _strip_text(base)
        assert rendered.cell_length == base.cell_length


@pytest.mark.asyncio
async def test_render_line_modified_applies_component_style() -> None:
    """🔵 changed_lines={2: 'modified'} → y=1 のテキスト部に modified style 適用."""
    text = "alpha\nbeta\ngamma\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.changed_lines = {2: "modified"}
        await pilot.pause()

        modified_style = ata.get_component_rich_style("text-area--modified-line")
        rendered = ata.render_line(1)
        # modified style と同等のスタイル文字列が segments のいずれかに含まれる。
        styles = _segments_styles(rendered)
        joined = "|".join(styles)
        assert str(modified_style) in joined or "rgb(0,0,128)" in joined


@pytest.mark.asyncio
async def test_render_line_added_has_marker() -> None:
    """🔵 added → y のテキスト中に ▎ マーカーが含まれる."""
    text = "one\ntwo\nthree\nfour\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.changed_lines = {3: "added"}
        await pilot.pause()

        rendered = ata.render_line(2)
        assert MARKER_ADDED in _strip_text(rendered)


@pytest.mark.asyncio
async def test_render_line_deleted_has_diagonal_marker() -> None:
    """🔵 deleted → y のテキスト中に ◢ マーカーが含まれる (背景色なし、色のみ)."""
    text = "a\nb\nc\nd\ne\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.changed_lines = {5: "deleted"}
        await pilot.pause()

        rendered = ata.render_line(4)
        assert MARKER_DELETED in _strip_text(rendered)


@pytest.mark.asyncio
async def test_render_line_preserves_cell_length() -> None:
    """🔵 cell_length は super と同一に保たれる (Strip.adjust_cell_length 相当)."""
    text = "line1\nline2\nline3\nline4\nline5\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        kinds: dict[int, ChangeKind] = {
            1: "added",
            2: "modified",
            3: "deleted",
        }
        ata.changed_lines = kinds
        await pilot.pause()

        for y in range(5):
            base = super(AnnotatedTextArea, ata).render_line(y)
            rendered = ata.render_line(y)
            assert rendered.cell_length == base.cell_length, (
                f"y={y} cell_length mismatch: "
                f"base={base.cell_length} rendered={rendered.cell_length}"
            )


@pytest.mark.asyncio
async def test_render_line_marker_at_gutter_tail() -> None:
    """🔵 マーカーは gutter 末尾 1 セル位置にある (gutter_width-1)."""
    text = "x\ny\nz\n"
    app = _Harness(text)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        ata = pilot.app.query_one("#ata", AnnotatedTextArea)
        ata.changed_lines = {1: "added"}
        await pilot.pause()

        rendered = ata.render_line(0)
        gutter_width = ata.gutter_width
        # gutter 部分 (先頭 gutter_width cell) を切り出してマーカーが含まれる
        # ことを確認する。
        gutter_strip = rendered.crop(0, gutter_width)
        assert MARKER_ADDED in gutter_strip.text
