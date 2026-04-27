"""Tests for `services.git_info.get_diff` scope keyword argument."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from aidd_fv.services.git_info import (
    GitCommandError,
    NotAGitRepoError,
    get_diff,
)


def _git_env() -> dict[str, str]:
    # 🔵 Intent: グローバル設定の影響を排除して再現性を担保する。
    return {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
    }


def _stage(repo: Path, *paths: str) -> None:
    subprocess.run(
        ["git", "add", *paths],
        cwd=repo,
        check=True,
        capture_output=True,
        env=_git_env(),
    )


def test_get_diff_default_scope_is_unstaged(git_repo: Path) -> None:
    # 🔵 Intent: scope 省略時は既存挙動 (unstaged) と一致する。
    file_path = git_repo / "file.txt"
    file_path.write_text("changed\n")
    diff = get_diff(git_repo, file_path)
    assert "+changed" in diff
    assert "-initial" in diff


def test_get_diff_unstaged_explicit(git_repo: Path) -> None:
    file_path = git_repo / "file.txt"
    file_path.write_text("changed\n")
    diff = get_diff(git_repo, file_path, scope="unstaged")
    assert "+changed" in diff
    assert "-initial" in diff


def test_get_diff_unstaged_returns_empty_for_staged_only(git_repo: Path) -> None:
    # 🔵 Intent: staged-only の変更は unstaged scope では空文字を返す。
    file_path = git_repo / "file.txt"
    file_path.write_text("staged-content\n")
    _stage(git_repo, "file.txt")
    assert get_diff(git_repo, file_path, scope="unstaged") == ""


def test_get_diff_staged_returns_cached_diff(git_repo: Path) -> None:
    # 🔵 Intent: staged の差分が --cached で取得できる。
    file_path = git_repo / "file.txt"
    file_path.write_text("staged-content\n")
    _stage(git_repo, "file.txt")
    diff = get_diff(git_repo, file_path, scope="staged")
    assert "+staged-content" in diff
    assert "-initial" in diff


def test_get_diff_staged_empty_when_only_unstaged(git_repo: Path) -> None:
    file_path = git_repo / "file.txt"
    file_path.write_text("changed-not-staged\n")
    assert get_diff(git_repo, file_path, scope="staged") == ""


def test_get_diff_head_combines_staged_and_unstaged(git_repo: Path) -> None:
    # 🔵 Intent: head scope は staged と unstaged の合算 diff を返す。
    file_path = git_repo / "file.txt"
    # 1 段目: staged
    file_path.write_text("staged-line\n")
    _stage(git_repo, "file.txt")
    # 2 段目: 追加で unstaged
    file_path.write_text("staged-line\nunstaged-line\n")
    diff = get_diff(git_repo, file_path, scope="head")
    assert "+staged-line" in diff
    assert "+unstaged-line" in diff
    assert "-initial" in diff


def test_get_diff_unchanged_all_scopes_return_empty(git_repo: Path) -> None:
    file_path = git_repo / "file.txt"
    assert get_diff(git_repo, file_path, scope="unstaged") == ""
    assert get_diff(git_repo, file_path, scope="staged") == ""
    assert get_diff(git_repo, file_path, scope="head") == ""


def test_get_diff_non_git_raises_for_each_scope(non_git_dir: Path) -> None:
    target = non_git_dir / "x.txt"
    for scope in ("unstaged", "staged", "head"):
        with pytest.raises(NotAGitRepoError):
            get_diff(non_git_dir, target, scope=scope)  # type: ignore[arg-type]


def test_get_diff_command_error_propagates(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 🔵 Intent: git バイナリが非ゼロで終了する場合 GitCommandError が伝搬する。
    # git_info を package 化したため、get_diff が直接参照する submodule
    # (branch.py) の _run_git バインドを差し替える。
    from aidd_fv.services.git_info import branch as _branch

    real_run_git = _branch._run_git

    def fake_run_git(cwd: Path, args: list[str]):
        if args and args[0] == "diff":
            return subprocess.CompletedProcess(
                args=["git", *args],
                returncode=128,
                stdout="",
                stderr="fatal: bad revision",
            )
        return real_run_git(cwd, args)

    monkeypatch.setattr(_branch, "_run_git", fake_run_git)
    with pytest.raises(GitCommandError):
        get_diff(git_repo, git_repo / "file.txt", scope="head")


def test_get_diff_argv_mapping(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # 🔵 Intent: scope ごとの argv マッピングを固定表どおり組み立てる。
    # _ensure_git_repo は runner.is_git_repo を参照するため runner 側を直接差し替える。
    from aidd_fv.services.git_info import branch as _branch
    from aidd_fv.services.git_info import runner as _runner

    captured: list[list[str]] = []

    def fake_is_repo(cwd: Path) -> bool:
        return True

    def fake_run_git(cwd: Path, args: list[str]):
        captured.append(list(args))
        return subprocess.CompletedProcess(
            args=["git", *args], returncode=0, stdout="", stderr=""
        )

    monkeypatch.setattr(_runner, "is_git_repo", fake_is_repo)
    monkeypatch.setattr(_branch, "_run_git", fake_run_git)

    target = tmp_path / "a.txt"
    get_diff(tmp_path, target, scope="unstaged")
    get_diff(tmp_path, target, scope="staged")
    get_diff(tmp_path, target, scope="head")

    assert captured == [
        ["diff", "--", str(target)],
        ["diff", "--cached", "--", str(target)],
        ["diff", "HEAD", "--", str(target)],
    ]
