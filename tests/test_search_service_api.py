"""Tests for services/search_service.SearchService aggregate API.

🔵 タスク005 (005-search-service-api.md) Test Strategy に完全準拠。
file-name 検索 + grep 検索を並列実行する SearchService の集約 API を検証する。
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from aidd_fv.services import search_service as search_service_module
from aidd_fv.services.search_service import (
    SearchQuery,
    SearchResult,
    SearchService,
)

# 【flaky 対策】: rg を伴うテストは asyncio.create_subprocess_exec を多用するため
# xdist 12 worker 並列下で posix_spawn の競合に起因する確率的失敗 (SIGSEGV 含む)
# が起きうる。`subprocess_search_rg` group に固定し test_search_service_grep.py と
# 同一 worker に揃えて、subprocess 起動の並列度を下げる。
# 🔵 信頼性レベル: docs/dev/notes/pytest-xdist-policy.md / verify-2026-04-28-rerun.md
# 「Recommendations」項に基づく対策のため青信号。
pytestmark = pytest.mark.xdist_group("subprocess_search_rg")

_RG_AVAILABLE = shutil.which("rg") is not None


def _write(root: Path, rel: str, content: str) -> None:
    """テスト用ファイル作成ヘルパ (親ディレクトリも作る)。"""
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


@pytest.mark.skipif(not _RG_AVAILABLE, reason="ripgrep not installed")
async def test_search_returns_both_hits_when_rg_available(tmp_path: Path) -> None:
    # 🔵 rg 利用可: file_name_hits / grep_hits 双方が埋まる
    _write(tmp_path, "needle.txt", "alpha\nneedle here\nbeta\n")
    _write(tmp_path, "other.txt", "needle in body\n")

    query = SearchQuery(keyword="needle", root=tmp_path)
    service = SearchService(tmp_path)
    result = await service.search(query)

    assert isinstance(result, SearchResult)
    assert result.error is None
    # 🔵 ファイル名一致は needle.txt のみ
    fn_paths = {h.path.as_posix() for h in result.file_name_hits}
    assert fn_paths == {"needle.txt"}
    # 🔵 grep は両ファイルの行をヒット
    grep_paths = {h.path.as_posix() for h in result.grep_hits}
    assert grep_paths == {"needle.txt", "other.txt"}


@pytest.mark.skipif(not _RG_AVAILABLE, reason="ripgrep not installed")
async def test_search_result_query_is_preserved(tmp_path: Path) -> None:
    # 🔵 SearchResult.query には渡した query がそのまま格納される
    _write(tmp_path, "a.txt", "kw\n")
    query = SearchQuery(keyword="kw", root=tmp_path, max_files=10, max_matches=20)
    result = await SearchService(tmp_path).search(query)
    assert result.query is query


async def test_search_returns_error_when_rg_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 rg 未導入: error メッセージ、grep_hits 空、file_name_hits は通常通り
    _write(tmp_path, "foo.py", "irrelevant\n")
    _write(tmp_path, "bar.py", "irrelevant\n")

    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: False)

    query = SearchQuery(keyword="foo", root=tmp_path)
    result = await SearchService(tmp_path).search(query)

    assert result.error is not None
    assert "ripgrep が見つかりません" in result.error
    assert result.grep_hits == ()
    assert result.grep_truncated is False
    fn_paths = {h.path.as_posix() for h in result.file_name_hits}
    assert fn_paths == {"foo.py"}


async def test_is_ripgrep_available_delegates_to_module(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 🔵 SearchService.is_ripgrep_available は module 関数の差し替えに追従する
    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: False)
    assert SearchService(tmp_path).is_ripgrep_available() is False

    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: True)
    assert SearchService(tmp_path).is_ripgrep_available() is True


async def test_grep_cancellation_propagates_to_file_name_search(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 外部から search() がキャンセルされた場合、gather 内の file_name 側も
    # キャンセルされる (asyncio.gather の return_exceptions=False の既定挙動)
    file_name_cancelled = asyncio.Event()
    grep_cancelled = asyncio.Event()

    async def _slow_file_names(
        *, root: Path, keyword: str, max_files: int
    ) -> tuple[tuple[object, ...], bool]:
        try:
            await asyncio.sleep(10)
            return ((), False)
        except asyncio.CancelledError:
            file_name_cancelled.set()
            raise

    async def _slow_grep(
        *,
        root: Path,
        keyword: str,
        max_matches: int,
        context_lines: int,
    ) -> tuple[tuple[object, ...], bool]:
        try:
            await asyncio.sleep(10)
            return ((), False)
        except asyncio.CancelledError:
            grep_cancelled.set()
            raise

    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: True)
    monkeypatch.setattr(search_service_module, "search_file_names", _slow_file_names)
    monkeypatch.setattr(search_service_module, "search_grep", _slow_grep)

    query = SearchQuery(keyword="needle", root=tmp_path)

    async def _runner() -> SearchResult:
        return await SearchService(tmp_path).search(query)

    task = asyncio.create_task(_runner())
    # 🔵 子タスクが await asyncio.sleep に入るまで yield する
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    # 🔵 gather 内の双方が CancelledError を受信する
    assert file_name_cancelled.is_set()
    assert grep_cancelled.is_set()


async def test_truncated_flags_propagate_from_underlying_functions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 file_name_truncated / grep_truncated が下位関数の戻り値どおりに伝搬
    async def _fn_truncated(
        *, root: Path, keyword: str, max_files: int
    ) -> tuple[tuple[object, ...], bool]:
        return ((), True)

    async def _grep_truncated(
        *,
        root: Path,
        keyword: str,
        max_matches: int,
        context_lines: int,
    ) -> tuple[tuple[object, ...], bool]:
        return ((), True)

    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: True)
    monkeypatch.setattr(search_service_module, "search_file_names", _fn_truncated)
    monkeypatch.setattr(search_service_module, "search_grep", _grep_truncated)

    query = SearchQuery(keyword="x", root=tmp_path)
    result = await SearchService(tmp_path).search(query)

    assert result.file_name_truncated is True
    assert result.grep_truncated is True
    assert result.error is None


async def test_truncated_propagates_when_rg_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 rg 未導入経路でも file_name_truncated は下位の戻り値どおり伝搬
    async def _fn_truncated(
        *, root: Path, keyword: str, max_files: int
    ) -> tuple[tuple[object, ...], bool]:
        return ((), True)

    monkeypatch.setattr(search_service_module, "is_ripgrep_available", lambda: False)
    monkeypatch.setattr(search_service_module, "search_file_names", _fn_truncated)

    query = SearchQuery(keyword="x", root=tmp_path)
    result = await SearchService(tmp_path).search(query)

    assert result.file_name_truncated is True
    assert result.grep_truncated is False
    assert result.error is not None
