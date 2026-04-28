"""Tests for services/search_service.search_file_names (.gitignore準拠ファイル名検索).

🔵 タスク003 (003-file-name-search.md) Test Strategy に完全準拠。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from aidd_fv.services.search_service import FileNameHit, search_file_names


def _make_files(root: Path, rel_paths: list[str]) -> None:
    """テスト用に root 配下にファイル群を作成するヘルパ。"""
    for rel in rel_paths:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("dummy\n", encoding="utf-8")


async def test_keyword_foo_matches_two(tmp_path: Path) -> None:
    # 🔵 a/foo.py, b/foo_test.py が "foo" にマッチ。bar.py は不一致
    _make_files(tmp_path, ["a/foo.py", "b/foo_test.py", "bar.py"])

    hits, truncated = await search_file_names(
        root=tmp_path, keyword="foo", max_files=50
    )
    paths = sorted(h.path.as_posix() for h in hits)
    assert paths == ["a/foo.py", "b/foo_test.py"]
    assert truncated is False


async def test_case_insensitive_match(tmp_path: Path) -> None:
    # 🔵 keyword="FOO" でも foo.py / foo_test.py に一致する
    _make_files(tmp_path, ["a/foo.py", "b/foo_test.py", "bar.py"])

    hits, truncated = await search_file_names(
        root=tmp_path, keyword="FOO", max_files=50
    )
    assert {h.path.as_posix() for h in hits} == {"a/foo.py", "b/foo_test.py"}
    assert truncated is False


async def test_gitignore_excludes_directory(tmp_path: Path) -> None:
    # 🔵 .gitignore に b/ を書くと b/foo_test.py が除外される
    _make_files(tmp_path, ["a/foo.py", "b/foo_test.py", "bar.py"])
    (tmp_path / ".gitignore").write_text("b/\n", encoding="utf-8")

    hits, truncated = await search_file_names(
        root=tmp_path, keyword="foo", max_files=50
    )
    paths = {h.path.as_posix() for h in hits}
    assert paths == {"a/foo.py"}
    assert truncated is False


async def test_dot_git_directory_always_excluded(tmp_path: Path) -> None:
    # 🔵 .git/objects/foo は .gitignore に書かなくても常に除外される
    _make_files(tmp_path, [".git/objects/foo", "a/foo.py"])

    hits, truncated = await search_file_names(
        root=tmp_path, keyword="foo", max_files=50
    )
    paths = {h.path.as_posix() for h in hits}
    assert paths == {"a/foo.py"}
    assert truncated is False


async def test_max_files_truncates(tmp_path: Path) -> None:
    # 🔵 max_files=1 で truncated=True、hitsは1件
    _make_files(tmp_path, ["a/foo.py", "b/foo_test.py"])

    hits, truncated = await search_file_names(root=tmp_path, keyword="foo", max_files=1)
    assert len(hits) == 1
    assert truncated is True
    assert isinstance(hits[0], FileNameHit)


async def test_no_match_returns_empty_tuple(tmp_path: Path) -> None:
    # 🔵 該当0件なら (tuple(), False)
    _make_files(tmp_path, ["a/foo.py"])

    hits, truncated = await search_file_names(
        root=tmp_path, keyword="zzznope", max_files=50
    )
    assert hits == ()
    assert truncated is False


async def test_basename_partial_match(tmp_path: Path) -> None:
    # 🔵 basename部分一致: "ar.p" → bar.py がヒット
    _make_files(tmp_path, ["bar.py", "foo.py"])

    hits, _ = await search_file_names(root=tmp_path, keyword="ar.p", max_files=50)
    assert {h.path.as_posix() for h in hits} == {"bar.py"}


async def test_extensionless_file_scanned(tmp_path: Path) -> None:
    # 🔵 拡張子なし Makefile も走査対象
    _make_files(tmp_path, ["Makefile", "src/main.py"])

    hits, _ = await search_file_names(root=tmp_path, keyword="makefile", max_files=50)
    assert {h.path.as_posix() for h in hits} == {"Makefile"}


async def test_cancelled_error_propagates(tmp_path: Path) -> None:
    # 🔵 asyncio.CancelledError は呼び出し側に伝播する
    # 大量ファイルを作っておき、検索中に cancel する
    _make_files(tmp_path, [f"dir{i}/foo_{i}.py" for i in range(50)])

    async def _runner() -> tuple[tuple[FileNameHit, ...], bool]:
        return await search_file_names(root=tmp_path, keyword="foo", max_files=10000)

    task = asyncio.create_task(_runner())
    # 🔵 即 cancel して伝播を確認
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_returns_relative_paths(tmp_path: Path) -> None:
    # 🔵 hit.path は root 相対パスであることを確認
    _make_files(tmp_path, ["sub/foo.py"])

    hits, _ = await search_file_names(root=tmp_path, keyword="foo", max_files=50)
    assert len(hits) == 1
    assert not hits[0].path.is_absolute()
    assert hits[0].path == Path("sub/foo.py")


async def test_no_gitignore_walks_all_files(tmp_path: Path) -> None:
    # 🔵 .gitignore が無くても走査は成功する（.git/ のみ除外）
    _make_files(tmp_path, ["a/foo.py", "b/foo.py"])

    hits, _ = await search_file_names(root=tmp_path, keyword="foo", max_files=50)
    assert {h.path.as_posix() for h in hits} == {"a/foo.py", "b/foo.py"}
