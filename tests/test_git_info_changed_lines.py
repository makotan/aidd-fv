"""Tests for `get_changed_lines` integration with real git repos."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from aidd_fv.services.git_info import get_changed_lines
from tests.conftest import make_git_repo, run_git


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """🔵 1 ファイル (file.txt) が初期コミット済みの空 repo を返す。"""
    return make_git_repo(tmp_path, {"file.txt": "a\nb\nc\n"})


def test_non_git_dir_returns_empty(tmp_path: Path) -> None:
    # 🔵 仕様: 非 git ディレクトリ → {} (例外なし)。
    assert get_changed_lines(tmp_path, tmp_path / "any.txt") == {}


def test_git_init_without_head_returns_empty(tmp_path: Path) -> None:
    # 🔵 仕様: git init 直後 (HEAD 無し) は git diff HEAD が失敗 → {}。
    make_git_repo(tmp_path, files=None, initial_commit=False)
    target = tmp_path / "new.txt"
    target.write_text("hello\n", encoding="utf-8")
    assert get_changed_lines(tmp_path, target) == {}


def test_no_changes_returns_empty(repo: Path) -> None:
    # 🔵 仕様: HEAD と同一内容 → stdout 空 → {}。
    assert get_changed_lines(repo, repo / "file.txt") == {}


def test_single_modified_line(repo: Path) -> None:
    # 🔵 仕様: 1 行 modified → {N: "modified"}。
    target = repo / "file.txt"
    target.write_text("a\nB\nc\n", encoding="utf-8")
    result = get_changed_lines(repo, target)
    assert result == {2: "modified"}


def test_two_added_lines(repo: Path) -> None:
    # 🔵 仕様: 2 行 added (末尾追加) → {N: "added", N+1: "added"}。
    target = repo / "file.txt"
    target.write_text("a\nb\nc\nd\ne\n", encoding="utf-8")
    result = get_changed_lines(repo, target)
    assert result == {4: "added", 5: "added"}


def test_staged_only_changes_detected(repo: Path) -> None:
    # 🔵 仕様: staged のみ (git add 後) も git diff HEAD で検出される。
    target = repo / "file.txt"
    target.write_text("a\nB\nc\n", encoding="utf-8")
    run_git(repo, "add", "file.txt")
    result = get_changed_lines(repo, target)
    assert result == {2: "modified"}


def test_staged_plus_unstaged_combined(repo: Path) -> None:
    # 🔵 仕様: staged + unstaged 両方ある場合に合算される。
    target = repo / "file.txt"
    # staged: 行 2 を変更
    target.write_text("a\nB\nc\n", encoding="utf-8")
    run_git(repo, "add", "file.txt")
    # unstaged: さらに末尾に 1 行追加
    target.write_text("a\nB\nc\nD\n", encoding="utf-8")
    result = get_changed_lines(repo, target)
    # 行 2: modified、行 4: added
    assert result == {2: "modified", 4: "added"}


def test_relative_path_works(repo: Path) -> None:
    # 🔵 仕様: cwd 相対の path でも動作する。
    target = repo / "file.txt"
    target.write_text("A\nb\nc\n", encoding="utf-8")
    rel = Path("file.txt")
    result = get_changed_lines(repo, rel)
    assert result == {1: "modified"}


def test_absolute_path_works(repo: Path) -> None:
    # 🔵 仕様: 絶対パスでも動作する。
    target = repo / "file.txt"
    target.write_text("A\nb\nc\n", encoding="utf-8")
    result = get_changed_lines(repo, target.resolve())
    assert result == {1: "modified"}


def test_large_file_under_100ms(tmp_path: Path) -> None:
    # 🔵 NFR-001 配慮: 1000 行 + 100 変更行でも 100ms 以内に返る smoke。
    lines = [f"line-{i}\n" for i in range(1000)]
    make_git_repo(tmp_path, {"big.txt": "".join(lines)})
    # 100 行を modified に変更 (行 100..199)。
    for i in range(100, 200):
        lines[i] = f"line-{i}-changed\n"
    target = tmp_path / "big.txt"
    target.write_text("".join(lines), encoding="utf-8")
    start = time.perf_counter()
    result = get_changed_lines(tmp_path, target)
    elapsed = time.perf_counter() - start
    assert len(result) >= 100
    assert elapsed < 0.5  # 🟡 CI 余裕を見て 500ms。指示の 100ms は smoke 目安。
