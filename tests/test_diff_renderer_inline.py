"""Tests for DiffRenderer.render_inline (Task 004)."""

from __future__ import annotations

import pytest
from rich.console import Console, Group
from rich.style import Style
from rich.text import Text

from aidd_fv.commands.widgets.diff_renderer import DiffRenderer, DiffStyles
from aidd_fv.services.diff_parser import DiffHunk, DiffLine, DiffPair


@pytest.fixture
def styles() -> DiffStyles:
    """🟡 Intent: テスト用 Style fixture (Style.null フォールバックも許容する)。"""
    return DiffStyles(
        added_bg=Style(bgcolor="green"),
        removed_bg=Style(bgcolor="red"),
        word_added=Style(color="green", bold=True),
        word_removed=Style(color="red", bold=True),
        gutter=Style(color="yellow"),
        lineno=Style(dim=True),
        header=Style(color="cyan", bold=True),
    )


def _texts_of(group: Group) -> list[Text]:
    return [r for r in group.renderables if isinstance(r, Text)]


def test_empty_hunks_returns_empty_group(styles: DiffStyles) -> None:
    renderer = DiffRenderer(styles)
    result = renderer.render_inline([])
    assert isinstance(result, Group)
    assert list(result.renderables) == []


def test_context_line_renders_both_linenos_and_space_sign(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "hello", 1, 1),
        right=DiffLine("context", "hello", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    # 1 行目は header、2 行目が context
    assert len(texts) == 2
    plain = texts[1].plain
    # lineno 桁数 = 1, 桁幅 = 2 (1 char + 1 space padding)
    # フォーマット: "<old> <new> <sign> <text>"
    # 各 lineno は 2 文字幅で右寄せ
    assert plain == "1 1   hello"
    # context 行は背景なし
    assert texts[1].style == "" or texts[1].style == Style()


def test_added_line_has_blank_old_lineno_and_added_bg(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=None,
        right=DiffLine("added", "new line", None, 5),
    )
    hunk = DiffHunk(header="@@ -1,0 +5 @@", old_start=1, new_start=5, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    assert len(texts) == 2
    line = texts[1]
    # 桁数 = 1 (max=5), 桁幅 = 2
    assert line.plain == "  5 + new line"
    # 行全体に added_bg
    assert line.style == styles.added_bg


def test_removed_line_has_blank_new_lineno_and_removed_bg(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("removed", "old line", 3, None),
        right=None,
    )
    hunk = DiffHunk(header="@@ -3 +0,0 @@", old_start=3, new_start=0, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    assert len(texts) == 2
    line = texts[1]
    assert line.plain == "3   - old line"
    assert line.style == styles.removed_bg


def test_modified_pair_expands_to_two_lines_with_word_diff(
    styles: DiffStyles,
) -> None:
    pair = DiffPair(
        left=DiffLine("modified_old", "hello world", 2, None),
        right=DiffLine("modified_new", "hello brave world", None, 2),
    )
    hunk = DiffHunk(header="@@ -2 +2 @@", old_start=2, new_start=2, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    # header + old + new = 3
    assert len(texts) == 3
    old_line = texts[1]
    new_line = texts[2]
    assert old_line.plain == "2   - hello world"
    assert new_line.plain == "  2 + hello brave world"
    assert old_line.style == styles.removed_bg
    assert new_line.style == styles.added_bg
    # word_diff の span が _spans に登場
    new_spans_styles = [span.style for span in new_line._spans]
    assert styles.word_added in new_spans_styles


def test_multiple_hunks_emit_header_each(styles: DiffStyles) -> None:
    h1 = DiffHunk(
        header="@@ -1 +1 @@",
        old_start=1,
        new_start=1,
        pairs=[
            DiffPair(
                left=DiffLine("context", "a", 1, 1),
                right=DiffLine("context", "a", 1, 1),
            )
        ],
    )
    h2 = DiffHunk(
        header="@@ -10 +10 @@",
        old_start=10,
        new_start=10,
        pairs=[
            DiffPair(
                left=DiffLine("context", "b", 10, 10),
                right=DiffLine("context", "b", 10, 10),
            )
        ],
    )
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([h1, h2])
    texts = _texts_of(group)
    # 2 hunks * (1 header + 1 line) = 4
    assert len(texts) == 4
    assert texts[0].plain == "@@ -1 +1 @@"
    assert texts[2].plain == "@@ -10 +10 @@"
    assert texts[0].style == styles.header
    assert texts[2].style == styles.header


def test_lineno_padding_uses_max_width_with_space(styles: DiffStyles) -> None:
    # 最大 lineno = 100 → 桁数 3 → 桁幅 4
    pair = DiffPair(
        left=DiffLine("context", "x", 1, 100),
        right=DiffLine("context", "x", 1, 100),
    )
    hunk = DiffHunk(header="@@ -1 +100 @@", old_start=1, new_start=100, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    line = texts[1]
    # "  1" + " " + "100" + " " + " " + " " + "x"
    # old= "  1 ", new="100 ", sign=" ", padding=" ", text="x"
    assert line.plain == "  1 100   x"


def test_null_styles_do_not_crash(styles: DiffStyles) -> None:
    null_styles = DiffStyles(
        added_bg=Style(),
        removed_bg=Style(),
        word_added=Style(),
        word_removed=Style(),
        gutter=Style(),
        lineno=Style(),
        header=Style(),
    )
    pair = DiffPair(
        left=DiffLine("modified_old", "foo", 1, None),
        right=DiffLine("modified_new", "bar", None, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(null_styles)
    group = renderer.render_inline([hunk])
    # rendering should succeed
    console = Console(record=True, width=80)
    console.print(group)
    output = console.export_text(styles=False)
    assert "foo" in output
    assert "bar" in output


def test_pair_with_both_none_is_skipped(styles: DiffStyles) -> None:
    """🟡 Intent: 防御的に両方 None の DiffPair を skip。"""
    pair = DiffPair(left=None, right=None)
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([hunk])
    texts = _texts_of(group)
    # header のみ
    assert len(texts) == 1


def test_export_text_contains_all_lines(styles: DiffStyles) -> None:
    h = DiffHunk(
        header="@@ -1,2 +1,2 @@",
        old_start=1,
        new_start=1,
        pairs=[
            DiffPair(
                left=DiffLine("context", "ctx", 1, 1),
                right=DiffLine("context", "ctx", 1, 1),
            ),
            DiffPair(
                left=DiffLine("removed", "del", 2, None),
                right=None,
            ),
            DiffPair(
                left=None,
                right=DiffLine("added", "ins", None, 2),
            ),
        ],
    )
    renderer = DiffRenderer(styles)
    group = renderer.render_inline([h])
    console = Console(record=True, width=120)
    console.print(group)
    out = console.export_text(styles=False)
    assert "@@ -1,2 +1,2 @@" in out
    assert "ctx" in out
    assert "del" in out
    assert "ins" in out
