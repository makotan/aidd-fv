"""Tests for `_parse_diff_hunks` pure function in git_info service."""

from __future__ import annotations

from aidd_fv.services.git_info import _parse_diff_hunks


def test_empty_string_returns_empty_dict() -> None:
    # 🔵 仕様: 空文字入力は空辞書を返す。
    assert _parse_diff_hunks("") == {}


def test_pure_addition_two_lines() -> None:
    # 🔵 仕様: b=0, d=2 → c〜c+d-1 (11,12) を added。
    diff = "@@ -10,0 +11,2 @@\n+a\n+b"
    assert _parse_diff_hunks(diff) == {11: "added", 12: "added"}


def test_pure_deletion_marks_only_one_line() -> None:
    # 🔵 仕様: b>0, d==0 → max(c, 1) のみ deleted。c=9 なので 9。
    diff = "@@ -10,2 +9,0 @@\n-a\n-b"
    assert _parse_diff_hunks(diff) == {9: "deleted"}


def test_equal_count_modified() -> None:
    # 🔵 仕様: b == d > 0 → 全 d 行 modified。
    diff = "@@ -10,2 +10,2 @@\n-a\n-b\n+A\n+B"
    assert _parse_diff_hunks(diff) == {10: "modified", 11: "modified"}


def test_omitted_count_treated_as_one() -> None:
    # 🔵 仕様: ,b ,d 省略時は b=d=1。同数なので modified。
    diff = "@@ -5 +5 @@\n-x\n+X"
    assert _parse_diff_hunks(diff) == {5: "modified"}


def test_multiple_hunks_independent() -> None:
    # 🔵 仕様: 複数 hunk を独立に処理する。
    diff = "@@ -1,0 +2,1 @@\n+x\n@@ -10,1 +11,1 @@\n-y\n+Y"
    assert _parse_diff_hunks(diff) == {2: "added", 11: "modified"}


def test_b_smaller_than_d_all_modified() -> None:
    # 🔵 VSCode 同等仕様: b=2, d=3 → 全 d 行 modified (10,11,12)。
    # VSCode の getChangeType は両方 != 0 のとき ChangeType.Modify を返し、
    # decoration を modifiedStart..modifiedEnd 全範囲に塗る。
    diff = "@@ -10,2 +10,3 @@\n-a\n-b\n+A\n+B\n+C"
    assert _parse_diff_hunks(diff) == {
        10: "modified",
        11: "modified",
        12: "modified",
    }


def test_one_to_three_all_modified() -> None:
    # 🔵 VSCode 同等仕様: b=1, d=3 → 全 d 行 modified (10,11,12)。
    diff = "@@ -10,1 +10,3 @@\n-a\n+A\n+B\n+C"
    assert _parse_diff_hunks(diff) == {
        10: "modified",
        11: "modified",
        12: "modified",
    }


def test_b_greater_than_d_all_modified() -> None:
    # 🔵 VSCode 同等仕様: b=3, d=2 → 全 d 行 modified (10,11)。
    # VSCode は削除分の三角マーカーを別 decoration として付与するが、
    # aidd-fv の dict[int, ChangeKind] では modified 範囲のみ表現する。
    diff = "@@ -10,3 +10,2 @@\n-a\n-b\n-c\n+A\n+B"
    assert _parse_diff_hunks(diff) == {10: "modified", 11: "modified"}


def test_three_to_one_all_modified() -> None:
    # 🔵 VSCode 同等仕様: b=3, d=1 → 全 d 行 modified (10 のみ)。
    diff_same_line = "@@ -10,3 +10,1 @@\n-a\n-b\n-c\n+A"
    assert _parse_diff_hunks(diff_same_line) == {10: "modified"}


def test_invalid_hunk_header_lines_are_ignored() -> None:
    # 🔵 仕様: regex 不一致行は無視され、他の hunk は正常処理される。
    diff = (
        "diff --git a/foo b/foo\n"
        "index 0000000..1111111 100644\n"
        "--- a/foo\n"
        "+++ b/foo\n"
        "@@ -10,0 +11,1 @@\n"
        "+only-add\n"
    )
    assert _parse_diff_hunks(diff) == {11: "added"}


def test_priority_modified_overwrites_added() -> None:
    # 🔵 仕様: 衝突時は modified > added。
    # hunk1: 行 5 が added、 hunk2: 行 5 が modified → modified が勝つ。
    diff = "@@ -1,0 +5,1 @@\n+x\n@@ -5,1 +5,1 @@\n-y\n+Y\n"
    assert _parse_diff_hunks(diff) == {5: "modified"}


def test_priority_added_overwrites_deleted() -> None:
    # 🔵 仕様: 衝突時は added > deleted。
    # hunk1: 行 5 が deleted、 hunk2: 行 5 が added → added が勝つ。
    diff = "@@ -5,1 +5,0 @@\n-x\n@@ -10,0 +5,1 @@\n+y\n"
    assert _parse_diff_hunks(diff) == {5: "added"}


def test_context_lines_are_ignored() -> None:
    # 🔵 仕様: 空白で始まる context line はカウントしない。
    # b=d=1 同数 → modified のみ。
    diff = "@@ -10,1 +10,1 @@\n context-line\n-old\n+new"
    assert _parse_diff_hunks(diff) == {10: "modified"}


def test_pure_deletion_clamps_c_to_one() -> None:
    # 🔵 仕様: b>0, d==0 で c=0 のとき max(c, 1) = 1 が deleted。
    diff = "@@ -1,2 +0,0 @@\n-a\n-b"
    assert _parse_diff_hunks(diff) == {1: "deleted"}
