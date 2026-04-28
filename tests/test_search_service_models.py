"""検索データモデル (SearchQuery / FileNameHit / GrepHit / SearchResult) のテスト。

🔵 タスク002 (002-search-data-models.md) Test Strategy に完全準拠。
"""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from aidd_fv.services.search_service import (
    FileNameHit,
    GrepHit,
    SearchQuery,
    SearchResult,
)


def test_search_query_is_frozen() -> None:
    # 🔵 frozen=True により再代入で FrozenInstanceError が出る
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    with pytest.raises(FrozenInstanceError):
        query.keyword = "x"  # type: ignore[misc]


def test_search_query_default_values() -> None:
    # 🔵 デフォルト値: max_files=50, max_matches=100, context_lines=2
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    assert query.max_files == 50
    assert query.max_matches == 100
    assert query.context_lines == 2


def test_search_query_custom_values() -> None:
    # 🔵 全フィールドを明示指定して構築できる
    query = SearchQuery(
        keyword="bar",
        root=Path("/proj"),
        max_files=10,
        max_matches=20,
        context_lines=5,
    )
    assert query.keyword == "bar"
    assert query.root == Path("/proj")
    assert query.max_files == 10
    assert query.max_matches == 20
    assert query.context_lines == 5


def test_grep_hit_before_after_are_tuples() -> None:
    # 🔵 before / after が tuple であることを isinstance で確認
    hit = GrepHit(
        path=Path("a.py"),
        line=10,
        before=("prev1", "prev2"),
        matched="hit",
        after=("next1", "next2"),
    )
    assert isinstance(hit.before, tuple)
    assert isinstance(hit.after, tuple)
    assert hit.line == 10
    assert hit.matched == "hit"


def test_grep_hit_is_frozen() -> None:
    # 🔵 GrepHit も frozen=True
    hit = GrepHit(
        path=Path("a.py"),
        line=1,
        before=(),
        matched="x",
        after=(),
    )
    with pytest.raises(FrozenInstanceError):
        hit.line = 2  # type: ignore[misc]


def test_file_name_hit_is_hashable() -> None:
    # 🔵 frozen=True かつ Path は hashable なので set に投入可能
    h1 = FileNameHit(path=Path("a/b.py"))
    h2 = FileNameHit(path=Path("a/b.py"))
    h3 = FileNameHit(path=Path("c/d.py"))
    s = {h1, h2, h3}
    # 🔵 等価判定により h1 == h2 で重複排除される
    assert len(s) == 2
    assert h1 == h2
    assert h1 != h3


def test_search_result_construct_with_empty_tuples_no_error() -> None:
    # 🔵 error=None で空tupleでも矛盾なく構築できる
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )
    assert result.error is None
    assert result.file_name_hits == ()
    assert result.grep_hits == ()
    assert result.file_name_truncated is False
    assert result.grep_truncated is False
    assert result.query is query


def test_search_result_construct_with_error_and_empty_hits() -> None:
    # 🔵 ripgrep未導入時のような error 設定 + 空 hits でも構築可能
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
        error="ripgrep未インストール",
    )
    assert result.error == "ripgrep未インストール"


def test_search_result_is_frozen() -> None:
    # 🔵 SearchResult も frozen=True
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    result = SearchResult(
        query=query,
        file_name_hits=(),
        grep_hits=(),
        file_name_truncated=False,
        grep_truncated=False,
    )
    with pytest.raises(FrozenInstanceError):
        result.error = "x"  # type: ignore[misc]


def test_search_result_with_populated_hits() -> None:
    # 🔵 hits を持つ SearchResult を構築できる
    query = SearchQuery(keyword="foo", root=Path("/tmp"))
    fn_hit = FileNameHit(path=Path("a.py"))
    grep_hit = GrepHit(
        path=Path("b.py"),
        line=3,
        before=("p",),
        matched="m",
        after=("n",),
    )
    result = SearchResult(
        query=query,
        file_name_hits=(fn_hit,),
        grep_hits=(grep_hit,),
        file_name_truncated=True,
        grep_truncated=True,
    )
    assert result.file_name_hits == (fn_hit,)
    assert result.grep_hits == (grep_hit,)
    assert result.file_name_truncated is True
    assert result.grep_truncated is True
