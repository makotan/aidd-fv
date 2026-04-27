"""Unit tests for the pure helper `format_changed_file_label`.

🔵 PRD §5.3 — OptionList Option 用の Rich Text を構築する純粋関数のテスト。
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text

from aidd_fv.commands.widgets.git_info_panel import format_changed_file_label
from aidd_fv.services.git_info import ChangedFile, StatusCode


def _make_cf(rel_path: str, code: StatusCode, symbol: str) -> ChangedFile:
    # 🔵 abs_path はテスト用にダミー (ロジックでは未使用)。
    return ChangedFile(
        abs_path=Path("/tmp") / rel_path,
        rel_path=rel_path,
        code=code,
        symbol=symbol,
    )


def _first_styled_span(text: Text):
    # 🔵 Rich Text.assemble は (str, style) のタプルを spans に追加する。
    # 最初の styled span (= symbol 部分) を返す。
    assert text.spans, "expected at least one styled span"
    return text.spans[0]


def _style_color_and_bold(span) -> tuple[str | None, bool]:
    # 🔵 span.style が Style インスタンスか文字列かを許容するヘルパ。
    style = span.style
    color_name: str | None
    bold: bool
    if hasattr(style, "color") and style.color is not None:
        color_obj = style.color
        # rich.color.Color は .name または .triplet を持つ。HEX 文字列で比較
        # したいので triplet→hex に変換する。
        triplet = getattr(color_obj, "triplet", None)
        if triplet is not None:
            color_name = "#{:02X}{:02X}{:02X}".format(*triplet)
        else:
            color_name = getattr(color_obj, "name", None)
        bold = bool(getattr(style, "bold", False))
    else:
        # フォールバック: 文字列指定
        s = str(style)
        color_name = s
        bold = "bold" in s
    return color_name, bold


def test_root_modified_one_line() -> None:
    cf = _make_cf("README.md", "modified", "M ")
    text = format_changed_file_label(cf)
    assert text.plain == "M  README.md"
    assert "\n" not in text.plain


def test_root_untracked_one_line() -> None:
    cf = _make_cf(".gitignore", "untracked", "??")
    text = format_changed_file_label(cf)
    assert text.plain == "?? .gitignore"
    assert "\n" not in text.plain


def test_deep_path_two_lines() -> None:
    cf = _make_cf(
        "src/aidd_fv/commands/widgets/git_info_panel.py",
        "modified",
        "M ",
    )
    text = format_changed_file_label(cf)
    assert text.plain == ("M  git_info_panel.py\n   src/aidd_fv/commands/widgets")


def test_two_level_path_two_lines() -> None:
    cf = _make_cf("tests/x.py", "staged", "A ")
    text = format_changed_file_label(cf)
    assert text.plain == "A  x.py\n   tests"


def test_symbol_style_modified() -> None:
    cf = _make_cf("a.py", "modified", "M ")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#F9E2AF"
    assert bold is False


def test_symbol_style_staged() -> None:
    cf = _make_cf("a.py", "staged", "A ")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#89B4FA"
    assert bold is False


def test_symbol_style_deleted() -> None:
    cf = _make_cf("a.py", "deleted", "D ")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#F38BA8"
    assert bold is False


def test_symbol_style_renamed() -> None:
    cf = _make_cf("a.py", "renamed", "R ")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#CBA6F7"
    assert bold is False


def test_symbol_style_untracked() -> None:
    cf = _make_cf("a.py", "untracked", "??")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#A6E3A1"
    assert bold is False


def test_symbol_style_conflict_bold() -> None:
    cf = _make_cf("a.py", "conflict", "UU")
    text = format_changed_file_label(cf)
    span = _first_styled_span(text)
    color, bold = _style_color_and_bold(span)
    assert color == "#EBA0AC"
    assert bold is True


def test_parent_style_dim() -> None:
    cf = _make_cf("src/foo/bar.py", "modified", "M ")
    text = format_changed_file_label(cf)
    # 🔵 深い階層では 2 つ以上の styled span (symbol + parent) があるはず。
    assert len(text.spans) >= 2
    parent_span = text.spans[-1]
    style_repr = str(parent_span.style)
    assert "dim" in style_repr


def test_no_wrap_and_overflow() -> None:
    cf = _make_cf("src/a.py", "modified", "M ")
    text = format_changed_file_label(cf)
    assert text.no_wrap is True
    assert text.overflow == "ellipsis"
