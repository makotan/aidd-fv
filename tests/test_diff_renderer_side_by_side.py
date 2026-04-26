"""Tests for DiffRenderer.render_side_by_side (Task 005)."""

from __future__ import annotations

import pytest
from rich.console import Console, Group
from rich.style import Style
from rich.table import Table
from rich.text import Text

from aidd_fv.commands.widgets.diff_renderer import DiffRenderer, DiffStyles
from aidd_fv.services.diff_parser import DiffHunk, DiffLine, DiffPair


@pytest.fixture
def styles() -> DiffStyles:
    """🟡 Intent: テスト用 Style fixture。"""
    return DiffStyles(
        added_bg=Style(bgcolor="green"),
        removed_bg=Style(bgcolor="red"),
        word_added=Style(color="green", bold=True),
        word_removed=Style(color="red", bold=True),
        gutter=Style(color="yellow"),
        lineno=Style(dim=True),
        header=Style(color="cyan", bold=True),
    )


def _renderables_of(group: Group) -> list[object]:
    return list(group.renderables)


def _tables_of(group: Group) -> list[Table]:
    return [r for r in group.renderables if isinstance(r, Table)]


def _texts_of(group: Group) -> list[Text]:
    return [r for r in group.renderables if isinstance(r, Text)]


def _capture(group: Group, width: int = 120) -> str:
    console = Console(record=True, width=width)
    console.print(group)
    return console.export_text(styles=False)


def test_empty_hunks_returns_empty_group(styles: DiffStyles) -> None:
    renderer = DiffRenderer(styles)
    result = renderer.render_side_by_side([], width=120)
    assert isinstance(result, Group)
    assert list(result.renderables) == []


def test_modified_pair_renders_left_and_right_on_same_row(
    styles: DiffStyles,
) -> None:
    pair = DiffPair(
        left=DiffLine("modified_old", "hello world", 2, None),
        right=DiffLine("modified_new", "hello brave world", None, 2),
    )
    hunk = DiffHunk(header="@@ -2 +2 @@", old_start=2, new_start=2, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    out = _capture(group, width=120)
    # 左右が同一行に並ぶ → 1 行内に両方の text が現れる
    lines = out.splitlines()
    found_row = None
    for line in lines:
        if "hello world" in line and "hello brave world" in line:
            found_row = line
            break
    assert found_row is not None, f"both texts not on same line: {out!r}"


def test_added_line_left_blank_right_has_plus_text(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=None,
        right=DiffLine("added", "new line", None, 5),
    )
    hunk = DiffHunk(header="@@ -1,0 +5 @@", old_start=1, new_start=5, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    out = _capture(group, width=120)
    # 右側に "+ new line" が表示される
    assert "new line" in out
    assert "+" in out
    # ヘッダ行を除く本体行を取得
    body_lines = [line for line in out.splitlines() if "new line" in line]
    assert len(body_lines) >= 1
    body = body_lines[0]
    # 左側カラムには lineno がない (空白埋め)
    # body の左半分に "5" は出ない (5 は new_lineno のみ)
    half = len(body) // 2
    left_half = body[:half]
    # left half には lineno 数字が出ない
    assert "new line" not in left_half


def test_removed_line_left_has_minus_right_blank(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("removed", "old line", 3, None),
        right=None,
    )
    hunk = DiffHunk(header="@@ -3 +0,0 @@", old_start=3, new_start=0, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    out = _capture(group, width=120)
    body_lines = [line for line in out.splitlines() if "old line" in line]
    assert len(body_lines) >= 1
    body = body_lines[0]
    # 左側に "old line"
    half = len(body) // 2
    left_half = body[:half]
    assert "old line" in left_half
    # 右側には text が出ない
    right_half = body[half:]
    assert "old line" not in right_half


def test_context_renders_both_sides_same_text(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "ctx", 1, 1),
        right=DiffLine("context", "ctx", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    out = _capture(group, width=120)
    body_lines = [line for line in out.splitlines() if "ctx" in line]
    assert len(body_lines) >= 1
    body = body_lines[0]
    # 左右両方に "ctx" が出る
    assert body.count("ctx") == 2


def test_hunk_header_at_start_is_text_with_header_style(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "x", 1, 1),
        right=DiffLine("context", "x", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    renderables = _renderables_of(group)
    # 先頭に header Text、続けて Table が並ぶ
    assert len(renderables) >= 2
    first = renderables[0]
    assert isinstance(first, Text)
    assert first.plain == "@@ -1 +1 @@"
    assert first.style == styles.header
    assert isinstance(renderables[1], Table)


def test_multiple_hunks_emit_header_then_table_each(styles: DiffStyles) -> None:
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
    group = renderer.render_side_by_side([h1, h2], width=120)
    renderables = _renderables_of(group)
    # header, table, header, table の順
    assert len(renderables) == 4
    assert isinstance(renderables[0], Text)
    assert isinstance(renderables[1], Table)
    assert isinstance(renderables[2], Text)
    assert isinstance(renderables[3], Table)
    assert renderables[0].plain == "@@ -1 +1 @@"
    assert renderables[2].plain == "@@ -10 +10 @@"


def test_modified_word_diff_spans_applied(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("modified_old", "hello world", 2, None),
        right=DiffLine("modified_new", "hello brave world", None, 2),
    )
    hunk = DiffHunk(header="@@ -2 +2 @@", old_start=2, new_start=2, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    # 中の Table のセルから Text を取り出して span を検証する。
    tables = _tables_of(group)
    assert len(tables) == 1
    table = tables[0]
    # rows は内部 _row_index_to_renderables 経由ではアクセスしづらいので、
    # columns の _cells から Text を回収する。
    cells: list[Text] = []
    for col in table.columns:
        for c in col._cells:
            if isinstance(c, Text):
                cells.append(c)
    # 左 (old) の Text に word_removed が、右 (new) の Text に word_added が含まれる
    found_word_added = False
    found_word_removed = False
    for cell in cells:
        for span in cell._spans:
            if span.style == styles.word_added:
                found_word_added = True
            if span.style == styles.word_removed:
                found_word_removed = True
    assert found_word_added, "word_added span not applied to right text"
    # removed は word_diff で必ず出るとは限らないため (削除単語ゼロの可能性)
    # ここでは added の付与のみ厳格チェックする。
    _ = found_word_removed


def test_width_120_text_columns_are_balanced(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "x", 1, 1),
        right=DiffLine("context", "x", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    assert len(tables) == 1
    table = tables[0]
    # 7 columns: lineno|sign|text|sep|lineno|sign|text
    assert len(table.columns) == 7
    # text 列幅 (index 2 と 6) が同じで lineno は 2 (1 桁 +1)
    lineno_w = table.columns[0].width
    sign_w = table.columns[1].width
    text_w_left = table.columns[2].width
    sep_w = table.columns[3].width
    text_w_right = table.columns[6].width
    assert text_w_left == text_w_right
    expected = (120 - lineno_w * 2 - sign_w * 2 - sep_w) // 2
    assert text_w_left == expected


def test_extremely_small_width_does_not_raise(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "abcdefg", 1, 1),
        right=DiffLine("context", "abcdefg", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    # width=10 (< lineno_w*2 + sign_w*2 + sep_w = 2+2+2+2+3 = 11) でも例外なし
    group = renderer.render_side_by_side([hunk], width=10)
    # render しても crash しない (wrap 後の出力を改行除去して header を確認)
    console = Console(record=True, width=10)
    console.print(group)
    out = console.export_text(styles=False)
    flat = out.replace("\n", "")
    assert "@@ -1 +1 @@" in flat


def test_lineno_width_scales_with_max_lineno(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "x", 1, 100),
        right=DiffLine("context", "x", 1, 100),
    )
    hunk = DiffHunk(header="@@ -1 +100 @@", old_start=1, new_start=100, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    # max_lineno=100 → digits=3 → lineno_w=4
    assert table.columns[0].width == 4
    assert table.columns[4].width == 4


def test_added_row_right_cell_has_added_bg(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=None,
        right=DiffLine("added", "ins", None, 1),
    )
    hunk = DiffHunk(header="@@ -1,0 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    # 右側 (text 列 = index 6) のセルに added_bg が乗る
    right_text_cells = list(table.columns[6]._cells)
    assert len(right_text_cells) == 1
    cell = right_text_cells[0]
    assert isinstance(cell, Text)
    assert cell.style == styles.added_bg


def test_removed_row_left_cell_has_removed_bg_and_right_no_bg(
    styles: DiffStyles,
) -> None:
    pair = DiffPair(
        left=DiffLine("removed", "del", 1, None),
        right=None,
    )
    hunk = DiffHunk(header="@@ -1 +0,0 @@", old_start=1, new_start=0, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    # 左 text 列 (index 2) に removed_bg、右 text 列 (index 6) は背景なし
    left_text_cells = list(table.columns[2]._cells)
    right_text_cells = list(table.columns[6]._cells)
    left_cell = left_text_cells[0]
    right_cell = right_text_cells[0]
    assert isinstance(left_cell, Text)
    assert isinstance(right_cell, Text)
    assert left_cell.style == styles.removed_bg
    # 右側は背景なし
    assert right_cell.style == "" or right_cell.style == Style()


def test_context_row_has_no_bg_on_either_side(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("context", "c", 1, 1),
        right=DiffLine("context", "c", 1, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    left_cell = list(table.columns[2]._cells)[0]
    right_cell = list(table.columns[6]._cells)[0]
    assert isinstance(left_cell, Text)
    assert isinstance(right_cell, Text)
    assert left_cell.style == "" or left_cell.style == Style()
    assert right_cell.style == "" or right_cell.style == Style()


def test_modified_row_both_cells_have_bg(styles: DiffStyles) -> None:
    pair = DiffPair(
        left=DiffLine("modified_old", "foo", 1, None),
        right=DiffLine("modified_new", "bar", None, 1),
    )
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    left_cell = list(table.columns[2]._cells)[0]
    right_cell = list(table.columns[6]._cells)[0]
    assert isinstance(left_cell, Text)
    assert isinstance(right_cell, Text)
    assert left_cell.style == styles.removed_bg
    assert right_cell.style == styles.added_bg


def test_pair_with_both_none_is_skipped(styles: DiffStyles) -> None:
    pair = DiffPair(left=None, right=None)
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    renderer = DiffRenderer(styles)
    group = renderer.render_side_by_side([hunk], width=120)
    tables = _tables_of(group)
    table = tables[0]
    # rows が 0 件
    assert len(list(table.columns[0]._cells)) == 0
