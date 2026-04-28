"""Tests for services/search_service.search_grep (ripgrep grep検索).

🔵 タスク004 (004-ripgrep-grep-search.md) Test Strategy に完全準拠。
ripgrep バイナリが未導入の環境では module 全体を skip する。
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from aidd_fv.services.search_service import GrepHit, search_grep

# 【flaky 対策】: 実 `rg` を `asyncio.create_subprocess_exec` 越しに起動するため、
# xdist 12 worker 並列下では posix_spawn 多重 fork 起因の SIGSEGV / 失敗が確率的
# に発生する (詳細: docs/dev/notes/pytest-xdist-policy.md, verify-2026-04-28-rerun.md)。
# `subprocess_search_rg` group に固定して同 group の API テストと同一 worker に
# まとめ、subprocess 起動の並列度を実質 1 worker 分まで下げる。
# 🔵 信頼性レベル: 既存ポリシー (`pytest.md` 「新規 Textual 系テストファイル」節と
# rerun 報告書「Recommendations」項) に基づくため青信号。
pytestmark = [
    pytest.mark.skipif(shutil.which("rg") is None, reason="ripgrep not installed"),
    pytest.mark.xdist_group("subprocess_search_rg"),
]


def _write(root: Path, rel: str, content: str) -> None:
    """テスト用ファイル作成ヘルパ (親ディレクトリも作る)。"""
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


async def test_basic_match_returns_grep_hit(tmp_path: Path) -> None:
    # 🔵 keyword 一致で GrepHit が返る (line/before/matched/after を確認)
    _write(
        tmp_path,
        "a.txt",
        "line1\nline2\nhello world\nline4\nline5\n",
    )
    hits, truncated = await search_grep(
        root=tmp_path, keyword="hello", max_matches=100, context_lines=2
    )
    assert truncated is False
    assert len(hits) == 1
    h = hits[0]
    assert isinstance(h, GrepHit)
    assert h.path == Path("a.txt")
    assert h.line == 3  # 🔵 1-based
    assert h.matched == "hello world"
    assert h.before == ("line1", "line2")
    assert h.after == ("line4", "line5")


async def test_before_after_partial_at_file_edges(tmp_path: Path) -> None:
    # 🔵 ファイル先頭/末尾では before/after が部分tuple
    _write(tmp_path, "head.txt", "hit here\nafter1\n")
    _write(tmp_path, "tail.txt", "before1\nbefore2\nbefore3\nhit here\n")

    hits, _ = await search_grep(
        root=tmp_path, keyword="hit", max_matches=100, context_lines=2
    )
    by_path = {h.path.as_posix(): h for h in hits}

    head = by_path["head.txt"]
    assert head.line == 1
    assert head.before == ()  # 🔵 先頭なので前文脈なし
    assert head.after == ("after1",)  # 🔵 後ろ 1 行のみ

    tail = by_path["tail.txt"]
    assert tail.line == 4
    assert tail.before == ("before2", "before3")
    assert tail.after == ()


async def test_matched_extracted_from_lines_text(tmp_path: Path) -> None:
    # 🔵 matched フィールドが ripgrep の lines.text から抽出される
    _write(tmp_path, "a.txt", "alpha beta gamma\n")
    hits, _ = await search_grep(
        root=tmp_path, keyword="beta", max_matches=10, context_lines=2
    )
    assert len(hits) == 1
    assert hits[0].matched == "alpha beta gamma"


async def test_max_matches_truncates(tmp_path: Path) -> None:
    # 🔵 max_matches=2 で truncated=True、hits は 2 件
    _write(
        tmp_path,
        "many.txt",
        "needle\n".join(["line"] * 6) + "\n",  # needle が複数回現れる
    )
    # 🔵 シンプルに 5 行 needle を仕込む
    _write(
        tmp_path,
        "many.txt",
        "needle\nneedle\nneedle\nneedle\nneedle\n",
    )
    hits, truncated = await search_grep(
        root=tmp_path, keyword="needle", max_matches=2, context_lines=2
    )
    assert truncated is True
    assert len(hits) == 2


async def test_fixed_string_with_regex_metachars(tmp_path: Path) -> None:
    # 🔵 keyword に正規表現メタ文字を含めても fixed-string として一致する
    _write(tmp_path, "a.txt", "value=foo.*bar\nplain text\n")
    hits, _ = await search_grep(
        root=tmp_path, keyword="foo.*bar", max_matches=10, context_lines=2
    )
    assert len(hits) == 1
    assert hits[0].matched == "value=foo.*bar"


async def test_rg_not_found_propagates_file_not_found(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 rg 未導入相当: PATH を空にして rg を解決不能にする
    monkeypatch.setenv("PATH", "")
    with pytest.raises(FileNotFoundError):
        await search_grep(
            root=tmp_path, keyword="anything", max_matches=10, context_lines=2
        )


async def test_cancelled_error_kills_process_and_reraises(tmp_path: Path) -> None:
    # 🔵 大量ファイルで rg を走らせ、即 cancel して例外伝播を確認
    for i in range(80):
        _write(tmp_path, f"d{i}/f{i}.txt", "needle\n" * 200)

    async def _runner() -> tuple[tuple[GrepHit, ...], bool]:
        return await search_grep(
            root=tmp_path, keyword="needle", max_matches=100000, context_lines=2
        )

    task = asyncio.create_task(_runner())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_binary_files_skipped(tmp_path: Path) -> None:
    # 🔵 ripgrep の既定挙動: バイナリファイルは skip
    bin_path = tmp_path / "blob.bin"
    # 🔵 NUL バイトを含むデータ → rg は binary 判定して skip
    bin_path.write_bytes(b"needle\x00\x01\x02needle\x00\n")
    _write(tmp_path, "text.txt", "needle here\n")

    hits, _ = await search_grep(
        root=tmp_path, keyword="needle", max_matches=100, context_lines=2
    )
    paths = {h.path.as_posix() for h in hits}
    assert paths == {"text.txt"}


async def test_line_number_is_1_based(tmp_path: Path) -> None:
    # 🔵 line 番号が 1-based で返る
    _write(tmp_path, "a.txt", "x\ny\nfoo\nz\n")
    hits, _ = await search_grep(
        root=tmp_path, keyword="foo", max_matches=10, context_lines=2
    )
    assert len(hits) == 1
    assert hits[0].line == 3


async def test_no_matches_returns_empty_tuple(tmp_path: Path) -> None:
    # 🔵 該当 0 件なら (tuple(), False)
    _write(tmp_path, "a.txt", "hello\n")
    hits, truncated = await search_grep(
        root=tmp_path, keyword="absent_keyword", max_matches=10, context_lines=2
    )
    assert hits == ()
    assert truncated is False


async def test_multiple_files_aggregated(tmp_path: Path) -> None:
    # 🔵 複数ファイルにまたがる match が一つのリストに集約される
    _write(tmp_path, "a.txt", "needle\n")
    _write(tmp_path, "sub/b.txt", "x\nneedle\n")

    hits, truncated = await search_grep(
        root=tmp_path, keyword="needle", max_matches=100, context_lines=2
    )
    assert truncated is False
    paths = {h.path.as_posix() for h in hits}
    assert paths == {"a.txt", "sub/b.txt"}
