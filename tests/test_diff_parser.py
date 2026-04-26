"""Unit tests for `parse_diff_to_pairs` (services.diff_parser)."""

from __future__ import annotations

from aidd_fv.services.diff_parser import (
    DiffHunk,
    DiffLine,
    DiffPair,
    parse_diff_to_pairs,
)


def test_empty_text_returns_empty_list() -> None:
    """🔵 空文字列入力 → `[]` を返す。"""
    assert parse_diff_to_pairs("") == []


def test_binary_header_only_returns_empty_list() -> None:
    """🔵 バイナリヘッダのみの入力 → `[]` を返す。"""
    diff_text = "Binary files a/foo.png and b/foo.png differ\n"
    assert parse_diff_to_pairs(diff_text) == []


def test_pure_addition_hunk() -> None:
    """🔵 単純追加: `+` のみの hunk → 各 pair が `(None, added)`。"""
    diff_text = (
        "diff --git a/foo.txt b/foo.txt\n"
        "--- a/foo.txt\n"
        "+++ b/foo.txt\n"
        "@@ -0,0 +1,3 @@\n"
        "+alpha\n"
        "+beta\n"
        "+gamma\n"
    )
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    hunk = hunks[0]
    assert hunk.old_start == 0
    assert hunk.new_start == 1
    assert hunk.header == "@@ -0,0 +1,3 @@"
    assert len(hunk.pairs) == 3
    expected_texts = ["alpha", "beta", "gamma"]
    for i, pair in enumerate(hunk.pairs):
        assert pair.left is None
        assert pair.right is not None
        assert pair.right.kind == "added"
        assert pair.right.text == expected_texts[i]
        assert pair.right.old_lineno is None
        assert pair.right.new_lineno == 1 + i


def test_pure_removal_hunk() -> None:
    """🔵 単純削除: `-` のみの hunk → 各 pair が `(removed, None)`。"""
    diff_text = "--- a/foo.txt\n+++ b/foo.txt\n@@ -5,3 +4,0 @@\n-old1\n-old2\n-old3\n"
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    hunk = hunks[0]
    assert hunk.old_start == 5
    assert hunk.new_start == 4
    assert len(hunk.pairs) == 3
    expected_texts = ["old1", "old2", "old3"]
    for i, pair in enumerate(hunk.pairs):
        assert pair.right is None
        assert pair.left is not None
        assert pair.left.kind == "removed"
        assert pair.left.text == expected_texts[i]
        assert pair.left.new_lineno is None
        assert pair.left.old_lineno == 5 + i


def test_equal_minus_plus_pairs_as_modified() -> None:
    """🔵 同数 -/+ (2 行ずつ) → 全て modified ペアで zip。"""
    diff_text = "@@ -10,2 +10,2 @@\n-old_a\n-old_b\n+new_a\n+new_b\n"
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    pairs = hunks[0].pairs
    assert len(pairs) == 2
    # ペア 0
    assert pairs[0].left is not None and pairs[0].right is not None
    assert pairs[0].left.kind == "modified_old"
    assert pairs[0].left.text == "old_a"
    assert pairs[0].left.old_lineno == 10
    assert pairs[0].left.new_lineno is None
    assert pairs[0].right.kind == "modified_new"
    assert pairs[0].right.text == "new_a"
    assert pairs[0].right.new_lineno == 10
    assert pairs[0].right.old_lineno is None
    # ペア 1
    assert pairs[1].left is not None and pairs[1].right is not None
    assert pairs[1].left.text == "old_b"
    assert pairs[1].left.old_lineno == 11
    assert pairs[1].right.text == "new_b"
    assert pairs[1].right.new_lineno == 11


def test_unequal_more_minus_remainder_pure_removed() -> None:
    """🔵 不均等 - 3 / + 1 → 最初 1 ペアが modified、残り 2 つは pure removed。"""
    diff_text = "@@ -1,3 +1,1 @@\n-old1\n-old2\n-old3\n+new1\n"
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    pairs = hunks[0].pairs
    assert len(pairs) == 3
    # 0: modified
    assert pairs[0].left is not None and pairs[0].right is not None
    assert pairs[0].left.kind == "modified_old"
    assert pairs[0].left.text == "old1"
    assert pairs[0].left.old_lineno == 1
    assert pairs[0].right.kind == "modified_new"
    assert pairs[0].right.text == "new1"
    assert pairs[0].right.new_lineno == 1
    # 1, 2: pure removed
    assert pairs[1].right is None and pairs[1].left is not None
    assert pairs[1].left.kind == "removed"
    assert pairs[1].left.text == "old2"
    assert pairs[1].left.old_lineno == 2
    assert pairs[2].right is None and pairs[2].left is not None
    assert pairs[2].left.kind == "removed"
    assert pairs[2].left.text == "old3"
    assert pairs[2].left.old_lineno == 3


def test_unequal_more_plus_remainder_pure_added() -> None:
    """🔵 不均等 - 1 / + 3 → 最初 1 ペアが modified、残り 2 つは pure added。"""
    diff_text = "@@ -1,1 +1,3 @@\n-old1\n+new1\n+new2\n+new3\n"
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    pairs = hunks[0].pairs
    assert len(pairs) == 3
    # 0: modified
    assert pairs[0].left is not None and pairs[0].right is not None
    assert pairs[0].left.kind == "modified_old"
    assert pairs[0].left.text == "old1"
    assert pairs[0].left.old_lineno == 1
    assert pairs[0].right.kind == "modified_new"
    assert pairs[0].right.text == "new1"
    assert pairs[0].right.new_lineno == 1
    # 1, 2: pure added
    assert pairs[1].left is None and pairs[1].right is not None
    assert pairs[1].right.kind == "added"
    assert pairs[1].right.text == "new2"
    assert pairs[1].right.new_lineno == 2
    assert pairs[2].left is None and pairs[2].right is not None
    assert pairs[2].right.kind == "added"
    assert pairs[2].right.text == "new3"
    assert pairs[2].right.new_lineno == 3


def test_multiple_hunks_with_context() -> None:
    """🔵 複数 hunk + context 混在 → DiffHunk 2 件、context ペアを含む。"""
    diff_text = (
        "diff --git a/foo.txt b/foo.txt\n"
        "--- a/foo.txt\n"
        "+++ b/foo.txt\n"
        "@@ -1,4 +1,4 @@\n"
        " ctx_a\n"
        "-old_a\n"
        "+new_a\n"
        " ctx_b\n"
        "@@ -10,3 +10,3 @@\n"
        " ctx_c\n"
        "-old_b\n"
        "+new_b\n"
    )
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 2

    h0 = hunks[0]
    assert h0.old_start == 1
    assert h0.new_start == 1
    # ctx_a, modified pair, ctx_b
    assert len(h0.pairs) == 3
    p0, p1, p2 = h0.pairs
    assert p0.left is not None and p0.right is not None
    assert p0.left.kind == "context"
    assert p0.right.kind == "context"
    assert p0.left.text == "ctx_a"
    assert p0.left.old_lineno == 1
    assert p0.right.new_lineno == 1
    # modified
    assert p1.left is not None and p1.right is not None
    assert p1.left.kind == "modified_old"
    assert p1.left.text == "old_a"
    assert p1.left.old_lineno == 2
    assert p1.right.kind == "modified_new"
    assert p1.right.text == "new_a"
    assert p1.right.new_lineno == 2
    # context
    assert p2.left is not None and p2.right is not None
    assert p2.left.kind == "context"
    assert p2.left.text == "ctx_b"
    assert p2.left.old_lineno == 3
    assert p2.right.new_lineno == 3

    h1 = hunks[1]
    assert h1.old_start == 10
    assert h1.new_start == 10
    assert len(h1.pairs) == 2
    q0, q1 = h1.pairs
    assert q0.left is not None and q0.left.kind == "context"
    assert q0.left.text == "ctx_c"
    assert q0.left.old_lineno == 10
    assert q1.left is not None and q1.right is not None
    assert q1.left.kind == "modified_old"
    assert q1.left.old_lineno == 11
    assert q1.right.kind == "modified_new"
    assert q1.right.new_lineno == 11


def test_no_newline_at_eof_marker_is_ignored() -> None:
    """🔵 `\\ No newline at end of file` 行は無視される。"""
    diff_text = (
        "@@ -1,1 +1,1 @@\n"
        "-old\n"
        "\\ No newline at end of file\n"
        "+new\n"
        "\\ No newline at end of file\n"
    )
    hunks = parse_diff_to_pairs(diff_text)
    assert len(hunks) == 1
    pairs = hunks[0].pairs
    assert len(pairs) == 1
    assert pairs[0].left is not None and pairs[0].right is not None
    assert pairs[0].left.kind == "modified_old"
    assert pairs[0].left.text == "old"
    assert pairs[0].right.kind == "modified_new"
    assert pairs[0].right.text == "new"


def test_diff_line_dataclass_is_frozen() -> None:
    """🔵 dataclass が frozen で同値比較できることのスモーク確認。"""
    a = DiffLine(kind="context", text="x", old_lineno=1, new_lineno=1)
    b = DiffLine(kind="context", text="x", old_lineno=1, new_lineno=1)
    assert a == b
    pair = DiffPair(left=a, right=b)
    hunk = DiffHunk(header="@@ -1 +1 @@", old_start=1, new_start=1, pairs=[pair])
    assert hunk.pairs[0].left == a
