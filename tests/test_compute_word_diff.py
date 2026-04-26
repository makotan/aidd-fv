"""Tests for compute_word_diff (Task 003, word-level diff)."""

from __future__ import annotations

from aidd_fv.commands.widgets.diff_renderer import (
    WORD_DIFF_MAX_LEN,
    WordSpan,
    compute_word_diff,
)


def _spans_text(spans: list[WordSpan], src: str) -> list[tuple[str, str]]:
    """🟡 Intent: span の (kind, text) を assertion しやすい形に展開する補助。"""
    return [(s.kind, src[s.start : s.end]) for s in spans]


def test_identical_strings_return_single_equal_span() -> None:
    old = "hello"
    new = "hello"
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == [WordSpan(0, len(old), "equal")]
    assert new_spans == [WordSpan(0, len(new), "equal")]


def test_completely_different_strings() -> None:
    old = "abc"
    new = "xyz"
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == [WordSpan(0, len(old), "removed")]
    assert new_spans == [WordSpan(0, len(new), "added")]


def test_common_prefix_with_trailing_diff() -> None:
    old = "foo bar"
    new = "foo baz"
    old_spans, new_spans = compute_word_diff(old, new)
    assert _spans_text(old_spans, old) == [("equal", "foo "), ("removed", "bar")]
    assert _spans_text(new_spans, new) == [("equal", "foo "), ("added", "baz")]


def test_middle_only_diff_three_spans() -> None:
    old = "x = 1"
    new = "x = 2"
    old_spans, new_spans = compute_word_diff(old, new)
    assert _spans_text(old_spans, old) == [
        ("equal", "x = "),
        ("removed", "1"),
    ]
    assert _spans_text(new_spans, new) == [
        ("equal", "x = "),
        ("added", "2"),
    ]


def test_word_level_not_char_level() -> None:
    old = "hello world"
    new = "hi world"
    old_spans, new_spans = compute_word_diff(old, new)
    # hello が丸ごと removed、hi が丸ごと added、" world" は equal
    assert _spans_text(old_spans, old) == [
        ("removed", "hello"),
        ("equal", " world"),
    ]
    assert _spans_text(new_spans, new) == [
        ("added", "hi"),
        ("equal", " world"),
    ]


def test_old_empty_returns_empty_old_and_added_new() -> None:
    old = ""
    new = "abc"
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == []
    assert new_spans == [WordSpan(0, len(new), "added")]


def test_new_empty_returns_removed_old_and_empty_new() -> None:
    old = "abc"
    new = ""
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == [WordSpan(0, len(old), "removed")]
    assert new_spans == []


def test_both_empty_returns_empty_lists() -> None:
    old_spans, new_spans = compute_word_diff("", "")
    assert old_spans == []
    assert new_spans == []


def test_short_circuit_when_old_exceeds_threshold() -> None:
    old = "a" * (WORD_DIFF_MAX_LEN + 1)
    new = "b"
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == [WordSpan(0, len(old), "equal")]
    assert new_spans == [WordSpan(0, len(new), "equal")]


def test_short_circuit_when_new_exceeds_threshold() -> None:
    old = "a"
    new = "b" * (WORD_DIFF_MAX_LEN + 1)
    old_spans, new_spans = compute_word_diff(old, new)
    assert old_spans == [WordSpan(0, len(old), "equal")]
    assert new_spans == [WordSpan(0, len(new), "equal")]


def test_threshold_boundary_not_short_circuited() -> None:
    old = "a" * WORD_DIFF_MAX_LEN
    new = "a" * WORD_DIFF_MAX_LEN
    old_spans, new_spans = compute_word_diff(old, new)
    # 等しい文字列なので equal 1 span
    assert old_spans == [WordSpan(0, len(old), "equal")]
    assert new_spans == [WordSpan(0, len(new), "equal")]


def test_adjacent_same_kind_spans_are_merged() -> None:
    # "a b c" の中で b だけが置換されるケース。token は ['a', ' ', 'b', ' ', 'c']
    # equal('a'), equal(' '), replace('b'->'B'), equal(' '), equal('c')
    # => 隣接 equal がマージされて equal "a ", removed "b", equal " c"
    old = "a b c"
    new = "a B c"
    old_spans, new_spans = compute_word_diff(old, new)
    assert _spans_text(old_spans, old) == [
        ("equal", "a "),
        ("removed", "b"),
        ("equal", " c"),
    ]
    assert _spans_text(new_spans, new) == [
        ("equal", "a "),
        ("added", "B"),
        ("equal", " c"),
    ]


def test_no_empty_spans_emitted() -> None:
    old = "alpha beta gamma"
    new = "alpha BETA gamma"
    old_spans, new_spans = compute_word_diff(old, new)
    for s in old_spans:
        assert s.start < s.end
    for s in new_spans:
        assert s.start < s.end


def test_old_spans_only_have_equal_or_removed_kind() -> None:
    old = "foo bar baz"
    new = "foo qux baz"
    old_spans, new_spans = compute_word_diff(old, new)
    for s in old_spans:
        assert s.kind in {"equal", "removed"}
    for s in new_spans:
        assert s.kind in {"equal", "added"}


def test_word_span_is_frozen_dataclass() -> None:
    span = WordSpan(0, 1, "equal")
    try:
        span.start = 5  # type: ignore[misc]
    except Exception:
        return
    raise AssertionError("WordSpan should be frozen")


def test_insert_only_in_middle() -> None:
    # old は "foo baz"、new は "foo bar baz" (中央に "bar " 挿入)
    old = "foo baz"
    new = "foo bar baz"
    old_spans, new_spans = compute_word_diff(old, new)
    # old は equal 1 span のみ、new は equal/added/equal の構造
    assert _spans_text(old_spans, old) == [("equal", "foo baz")]
    # new 側は added と equal を含む。すべての文字を再構成すると new と一致
    reconstructed = "".join(new[s.start : s.end] for s in new_spans)
    assert reconstructed == new
    kinds = [s.kind for s in new_spans]
    assert "added" in kinds


def test_delete_only_in_middle() -> None:
    old = "foo bar baz"
    new = "foo baz"
    old_spans, new_spans = compute_word_diff(old, new)
    assert _spans_text(new_spans, new) == [("equal", "foo baz")]
    reconstructed = "".join(old[s.start : s.end] for s in old_spans)
    assert reconstructed == old
    kinds = [s.kind for s in old_spans]
    assert "removed" in kinds
