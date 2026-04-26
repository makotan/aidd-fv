"""Tests for services/git_info.get_status_map.

🔵 PRD §5.3: porcelain v1 -z をパースして絶対パス→StatusCode の辞書を返す
純粋関数の網羅的テスト。FR-05 優先順位ルールも検証する。
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from agent_tsumiki.services.git_info import get_status_map


def _git_env() -> dict[str, str]:
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _abs(repo: Path, rel: str) -> Path:
    return (repo / rel).resolve()


def test_untracked_only(git_repo: Path) -> None:
    new_file = git_repo / "untracked.txt"
    new_file.write_text("new\n")
    result = get_status_map(git_repo)
    assert result.get(_abs(git_repo, "untracked.txt")) == "untracked"


def test_modified_unstaged(git_repo: Path) -> None:
    (git_repo / "file.txt").write_text("changed\n")
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "file.txt")] == "modified"


def test_staged_modification(git_repo: Path) -> None:
    env = _git_env()
    (git_repo / "file.txt").write_text("changed\n")
    subprocess.run(
        ["git", "add", "file.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "file.txt")] == "staged"


def test_mm_priority_staged(git_repo: Path) -> None:
    # 🔵 FR-05: MM は staged > modified の優先で staged になる。
    env = _git_env()
    (git_repo / "file.txt").write_text("changed-once\n")
    subprocess.run(
        ["git", "add", "file.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    (git_repo / "file.txt").write_text("changed-twice\n")
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "file.txt")] == "staged"


def test_added_file_is_staged(git_repo: Path) -> None:
    env = _git_env()
    (git_repo / "added.txt").write_text("a\n")
    subprocess.run(
        ["git", "add", "added.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "added.txt")] == "staged"


def test_added_then_modified_is_staged(git_repo: Path) -> None:
    env = _git_env()
    (git_repo / "added.txt").write_text("a\n")
    subprocess.run(
        ["git", "add", "added.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    # AM のために worktree を改変。
    (git_repo / "added.txt").write_text("a-modified\n")
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "added.txt")] == "staged"


def test_deleted_unstaged(git_repo: Path) -> None:
    (git_repo / "file.txt").unlink()
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "file.txt")] == "deleted"


def test_deleted_staged(git_repo: Path) -> None:
    env = _git_env()
    subprocess.run(
        ["git", "rm", "file.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    result = get_status_map(git_repo)
    assert result[_abs(git_repo, "file.txt")] == "deleted"


def test_renamed_only_new_side(git_repo: Path) -> None:
    env = _git_env()
    subprocess.run(
        ["git", "mv", "file.txt", "renamed.txt"],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    result = get_status_map(git_repo)
    assert result.get(_abs(git_repo, "renamed.txt")) == "renamed"
    # orig 側は無視されること。
    assert _abs(git_repo, "file.txt") not in result


def test_path_with_spaces(git_repo: Path) -> None:
    target = git_repo / "name with spaces.txt"
    target.write_text("x\n")
    result = get_status_map(git_repo)
    assert result.get(_abs(git_repo, "name with spaces.txt")) == "untracked"


def test_multibyte_path(git_repo: Path) -> None:
    target = git_repo / "日本語ファイル.txt"
    target.write_text("x\n")
    result = get_status_map(git_repo)
    assert result.get(_abs(git_repo, "日本語ファイル.txt")) == "untracked"


def test_ignored_is_skipped(git_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 🟡 推測: --porcelain=v1 -z は通常 !! を出力しないが、
    # 直接 _parse_porcelain_z を介さず subprocess を擬装してテスト。
    fake_stdout = "!! ignored.txt\x00"

    class _FakeResult:
        returncode = 0
        stdout = fake_stdout

    def _fake_run(*args: object, **kwargs: object) -> _FakeResult:
        return _FakeResult()

    # is_git_repo を True 化するのではなく、git_repo fixture をそのまま用いる。
    monkeypatch.setattr(
        "agent_tsumiki.services.git_info.subprocess.run",
        _fake_run,
    )
    # is_git_repo は True を返したい (subprocess.run が常に成功扱いになるため OK)。
    result = get_status_map(git_repo)
    assert result == {}


def test_non_git_dir_returns_empty(non_git_dir: Path) -> None:
    assert get_status_map(non_git_dir) == {}


def test_git_binary_missing_returns_empty(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 FileNotFoundError (git バイナリ不在) は空辞書扱い。
    def _raise(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("git not found")

    monkeypatch.setattr(
        "agent_tsumiki.services.git_info.subprocess.run",
        _raise,
    )
    assert get_status_map(git_repo) == {}


def test_conflict_uu(git_repo: Path) -> None:
    # 🔵 マージ競合 UU をシミュレートするため subprocess.run を擬装。
    fake_stdout = "UU file.txt\x00"

    class _FakeResult:
        returncode = 0
        stdout = fake_stdout

    call_log: list[list[str]] = []

    def _fake_run(cmd: list[str], *args: object, **kwargs: object) -> _FakeResult:
        call_log.append(cmd)
        return _FakeResult()

    with patch(
        "agent_tsumiki.services.git_info.subprocess.run",
        side_effect=_fake_run,
    ):
        result = get_status_map(git_repo)

    assert result[_abs(git_repo, "file.txt")] == "conflict"


def test_conflict_priority_over_other(git_repo: Path) -> None:
    # 🔵 AA / DD も conflict 扱い。
    fake_stdout = "AA a.txt\x00DD b.txt\x00AU c.txt\x00"

    class _FakeResult:
        returncode = 0
        stdout = fake_stdout

    def _fake_run(*args: object, **kwargs: object) -> _FakeResult:
        return _FakeResult()

    with patch(
        "agent_tsumiki.services.git_info.subprocess.run",
        side_effect=_fake_run,
    ):
        result = get_status_map(git_repo)

    assert result[_abs(git_repo, "a.txt")] == "conflict"
    assert result[_abs(git_repo, "b.txt")] == "conflict"
    assert result[_abs(git_repo, "c.txt")] == "conflict"


def test_rename_porcelain_format(git_repo: Path) -> None:
    # 🔵 porcelain v1 -z の rename: "R  NEW\x00ORIG\x00" 形式を直接テスト。
    fake_stdout = "R  new.txt\x00orig.txt\x00 M other.txt\x00"

    class _FakeResult:
        returncode = 0
        stdout = fake_stdout

    def _fake_run(*args: object, **kwargs: object) -> _FakeResult:
        return _FakeResult()

    with patch(
        "agent_tsumiki.services.git_info.subprocess.run",
        side_effect=_fake_run,
    ):
        result = get_status_map(git_repo)

    assert result[_abs(git_repo, "new.txt")] == "renamed"
    assert _abs(git_repo, "orig.txt") not in result
    assert result[_abs(git_repo, "other.txt")] == "modified"


def test_performance_10k_entries(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🟡 推測: 1 万エントリのパースが 1 秒以内であることを保証する。
    entries = "".join(f"?? file_{i}.txt\x00" for i in range(10_000))

    class _FakeResult:
        returncode = 0
        stdout = entries

    def _fake_run(*args: object, **kwargs: object) -> _FakeResult:
        return _FakeResult()

    monkeypatch.setattr(
        "agent_tsumiki.services.git_info.subprocess.run",
        _fake_run,
    )

    start = time.perf_counter()
    result = get_status_map(git_repo)
    elapsed = time.perf_counter() - start

    assert len(result) == 10_000
    assert elapsed < 1.0, f"parse took {elapsed:.3f}s, expected < 1s"
