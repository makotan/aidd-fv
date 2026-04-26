"""Tests for services/git_info."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from agent_tsumiki.services.git_info import (
    GitCommandError,
    GitStatus,
    NotAGitRepoError,
    get_branch,
    get_diff,
    get_status,
    get_status_short,
    is_git_repo,
)


def test_is_git_repo_true(git_repo: Path) -> None:
    assert is_git_repo(git_repo) is True


def test_is_git_repo_false(non_git_dir: Path) -> None:
    assert is_git_repo(non_git_dir) is False


def test_get_branch_initial(git_repo: Path) -> None:
    assert get_branch(git_repo) == "main"


def test_get_branch_non_git_raises(non_git_dir: Path) -> None:
    with pytest.raises(NotAGitRepoError):
        get_branch(non_git_dir)


def test_get_status_short_clean(git_repo: Path) -> None:
    assert get_status_short(git_repo) == ""


def test_get_status_short_modified(git_repo: Path) -> None:
    (git_repo / "file.txt").write_text("changed\n")
    out = get_status_short(git_repo)
    assert "file.txt" in out
    assert "M" in out


def test_get_status_short_non_git_raises(non_git_dir: Path) -> None:
    with pytest.raises(NotAGitRepoError):
        get_status_short(non_git_dir)


def test_get_diff_modified(git_repo: Path) -> None:
    file_path = git_repo / "file.txt"
    file_path.write_text("changed\n")
    diff = get_diff(git_repo, file_path)
    assert "+changed" in diff
    assert "-initial" in diff


def test_get_diff_unchanged(git_repo: Path) -> None:
    file_path = git_repo / "file.txt"
    assert get_diff(git_repo, file_path) == ""


def test_get_diff_non_git_raises(non_git_dir: Path) -> None:
    with pytest.raises(NotAGitRepoError):
        get_diff(non_git_dir, non_git_dir / "x.txt")


def test_get_status_returns_dataclass(git_repo: Path) -> None:
    status = get_status(git_repo)
    assert isinstance(status, GitStatus)
    assert status.branch == "main"
    assert status.status_short == ""


def test_get_status_with_modification(git_repo: Path) -> None:
    (git_repo / "file.txt").write_text("changed\n")
    status = get_status(git_repo)
    assert status.branch == "main"
    assert "file.txt" in status.status_short


def test_get_status_non_git_raises(non_git_dir: Path) -> None:
    with pytest.raises(NotAGitRepoError):
        get_status(non_git_dir)


def test_detached_head_returns_marker(git_repo: Path) -> None:
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }
    rev = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=git_repo,
        capture_output=True,
        text=True,
        check=True,
        env=env,
    ).stdout.strip()
    subprocess.run(
        ["git", "checkout", "--detach", rev],
        cwd=git_repo,
        check=True,
        capture_output=True,
        env=env,
    )
    assert get_branch(git_repo) == "(detached)"


def test_git_missing_raises_command_error(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", "")
    with pytest.raises((GitCommandError, FileNotFoundError)):
        get_status_short(git_repo)
