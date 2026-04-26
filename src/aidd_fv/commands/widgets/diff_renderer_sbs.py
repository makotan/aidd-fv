"""Side-by-side diff renderer helpers (Task 005).

🔵 Intent: PRD §FR-04 / §5.4 — DiffHunk のリストを 2 カラムの side-by-side
形式 (左旧 / 右新) で組み立てるヘルパ群。``DiffRenderer.render_side_by_side``
から呼び出される純粋関数として切り出している (500 行制限のため別ファイル)。
"""

from __future__ import annotations

from typing import Literal

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from aidd_fv.services.diff_parser import DiffHunk, DiffLine, DiffPair

# 🔵 sep カラム表示文字列。" │ " (3 セル)。
_SEP_TEXT: str = " │ "


def build_side_by_side_group(
    hunks: list[DiffHunk],
    width: int,
    *,
    styles: object,
    sign_for: object,
    lineno_str: object,
    bg_style: object,
    compute_max_lineno: object,
    compute_word_diff: object,
) -> RenderableType:
    """🔵 Intent: ``hunks`` を side-by-side でレンダする中核ロジック。

    依存関数を引数で受け取って疎結合化している。``DiffRenderer.render_side_by_side``
    から薄いラッパーとして呼ばれる想定。
    """
    if not hunks:
        return Group()

    max_lineno: int = compute_max_lineno(hunks)  # type: ignore[operator]
    digits = max(1, len(str(max_lineno)))
    lineno_w = digits + 1
    sign_w = 2
    sep_w = 3
    text_width = (width - lineno_w * 2 - sign_w * 2 - sep_w) // 2
    text_width = max(1, text_width)

    renderables: list[RenderableType] = []
    for hunk in hunks:
        renderables.append(Text(hunk.header, style=styles.header))  # type: ignore[attr-defined]
        renderables.append(
            _build_table(
                hunk,
                lineno_w=lineno_w,
                sign_w=sign_w,
                text_width=text_width,
                styles=styles,
                sign_for=sign_for,
                lineno_str=lineno_str,
                bg_style=bg_style,
                compute_word_diff=compute_word_diff,
            )
        )
    return Group(*renderables)


def _build_table(
    hunk: DiffHunk,
    *,
    lineno_w: int,
    sign_w: int,
    text_width: int,
    styles: object,
    sign_for: object,
    lineno_str: object,
    bg_style: object,
    compute_word_diff: object,
) -> Table:
    """🟡 Intent: 1 hunk 分の 7 列固定幅 Table を構築する。

    Columns: lineno|sign|text|sep|lineno|sign|text
    """
    table = Table(
        show_header=False,
        box=None,
        padding=0,
        expand=False,
        show_edge=False,
    )
    table.add_column(width=lineno_w, no_wrap=True, overflow="crop")
    table.add_column(width=sign_w, no_wrap=True, overflow="crop")
    table.add_column(width=text_width, no_wrap=True, overflow="crop")
    table.add_column(width=3, no_wrap=True, overflow="crop")
    table.add_column(width=lineno_w, no_wrap=True, overflow="crop")
    table.add_column(width=sign_w, no_wrap=True, overflow="crop")
    table.add_column(width=text_width, no_wrap=True, overflow="crop")

    for pair in hunk.pairs:
        cells = _build_row(
            pair,
            lineno_w=lineno_w,
            sign_w=sign_w,
            text_width=text_width,
            styles=styles,
            sign_for=sign_for,
            lineno_str=lineno_str,
            bg_style=bg_style,
            compute_word_diff=compute_word_diff,
        )
        if cells is None:
            continue
        table.add_row(*cells)
    return table


def _build_row(
    pair: DiffPair,
    *,
    lineno_w: int,
    sign_w: int,
    text_width: int,
    styles: object,
    sign_for: object,
    lineno_str: object,
    bg_style: object,
    compute_word_diff: object,
) -> list[Text] | None:
    """🟡 Intent: 1 つの DiffPair を 7 セルの ``Text`` リストに展開する。

    両方 None の場合は ``None`` を返して row 追加を skip する。
    """
    left = pair.left
    right = pair.right
    if left is None and right is None:
        return None

    sep_cell = Text(_SEP_TEXT)

    if (
        left is not None
        and right is not None
        and left.kind == "context"
        and right.kind == "context"
    ):
        left_cells = _side_cells(
            left,
            lineno_w,
            sign_w,
            text_width,
            "old",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        right_cells = _side_cells(
            right,
            lineno_w,
            sign_w,
            text_width,
            "new",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        return [*left_cells, sep_cell, *right_cells]

    if (
        left is not None
        and right is not None
        and left.kind == "modified_old"
        and right.kind == "modified_new"
    ):
        left_cells = _side_cells(
            left,
            lineno_w,
            sign_w,
            text_width,
            "old",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        right_cells = _side_cells(
            right,
            lineno_w,
            sign_w,
            text_width,
            "new",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        _apply_word_diff(
            left_cells[2],
            right_cells[2],
            left.text,
            right.text,
            styles,
            compute_word_diff,
        )
        return [*left_cells, sep_cell, *right_cells]

    if left is not None and right is None:
        left_cells = _side_cells(
            left,
            lineno_w,
            sign_w,
            text_width,
            "old",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        empty_cells = empty_side_cells(lineno_w, sign_w, text_width)
        return [*left_cells, sep_cell, *empty_cells]

    if right is not None and left is None:
        empty_cells = empty_side_cells(lineno_w, sign_w, text_width)
        right_cells = _side_cells(
            right,
            lineno_w,
            sign_w,
            text_width,
            "new",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
        return [*empty_cells, sep_cell, *right_cells]

    # 想定外 (defensive)
    if left is not None:
        left_cells = _side_cells(
            left,
            lineno_w,
            sign_w,
            text_width,
            "old",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
    else:
        left_cells = list(empty_side_cells(lineno_w, sign_w, text_width))
    if right is not None:
        right_cells = _side_cells(
            right,
            lineno_w,
            sign_w,
            text_width,
            "new",
            styles,
            sign_for,
            lineno_str,
            bg_style,
        )
    else:
        right_cells = list(empty_side_cells(lineno_w, sign_w, text_width))
    return [*left_cells, sep_cell, *right_cells]


def _side_cells(
    line: DiffLine,
    lineno_w: int,
    sign_w: int,
    text_width: int,
    side: Literal["old", "new"],
    styles: object,
    sign_for: object,
    lineno_str: object,
    bg_style: object,
) -> list[Text]:
    """🟢 Intent: 片側 (lineno / sign / text) の 3 セルを構築する。"""
    sign_char: str = sign_for(line.kind)  # type: ignore[operator]
    lineno_value = line.old_lineno if side == "old" else line.new_lineno
    lineno_text: str = lineno_str(lineno_value, lineno_w, line.kind, side=side)  # type: ignore[operator]
    lineno_cell = Text(lineno_text, style=styles.lineno)  # type: ignore[attr-defined]
    sign_cell = Text(f"{sign_char} ", style=styles.gutter)  # type: ignore[attr-defined]
    body = line.text
    if len(body) < text_width:
        body = body + " " * (text_width - len(body))
    text_cell = Text(body)
    bg = bg_style(line.kind, styles)  # type: ignore[operator]
    if bg is not None:
        text_cell.style = bg
        lineno_cell.style = bg
        sign_cell.style = bg
    return [lineno_cell, sign_cell, text_cell]


def empty_side_cells(
    lineno_w: int, sign_w: int, text_width: int
) -> tuple[Text, Text, Text]:
    """🟢 Intent: 空側の 3 セルを生成する (背景なし、空白埋め)。"""
    return (
        Text(" " * lineno_w),
        Text(" " * sign_w),
        Text(" " * text_width),
    )


def _apply_word_diff(
    left_text: Text,
    right_text: Text,
    old_body: str,
    new_body: str,
    styles: object,
    compute_word_diff: object,
) -> None:
    """🟡 Intent: side-by-side text セルへ word-diff span を stylize する。"""
    old_spans, new_spans = compute_word_diff(old_body, new_body)  # type: ignore[operator]
    for span in old_spans:
        if span.kind == "removed":
            left_text.stylize(styles.word_removed, span.start, span.end)  # type: ignore[attr-defined]
    for span in new_spans:
        if span.kind == "added":
            right_text.stylize(styles.word_added, span.start, span.end)  # type: ignore[attr-defined]
