"""Subprocess wrapper and error types for `git`.

🔵 Intent: 旧 git_info.py から「subprocess 起動と例外定義」だけを切り出した
最下層モジュール。他のサブモジュールはここに依存する。
"""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(Exception):
    """Base for git service errors."""


class NotAGitRepoError(GitError):
    """target path is not inside a git working tree."""


class GitCommandError(GitError):
    """A git subprocess returned a non-zero exit code."""

    def __init__(self, cmd: list[str], returncode: int, stderr: str) -> None:
        super().__init__(f"git {' '.join(cmd)} failed: {stderr}")
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr


def _run_git(cwd: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    # 🔵 タスク指示準拠: shell=False の argv 渡し、check=False で結果判定は呼び出し側。
    cmd = ["git", *args]
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def is_git_repo(cwd: Path) -> bool:
    # 🔵 タスク指示準拠: rev-parse --is-inside-work-tree の returncode で判定。
    # 🟡 推測: git バイナリ自体が無い場合は呼び出し側に FileNotFoundError を伝搬させ、
    # 「非 git ディレクトリ」と「git 不在環境」を区別できるようにする。
    result = _run_git(cwd, ["rev-parse", "--is-inside-work-tree"])
    return result.returncode == 0


def _ensure_git_repo(cwd: Path) -> None:
    # 🔵 タスク指示準拠: is_git_repo 以外は非 git で NotAGitRepoError を投げる。
    if not is_git_repo(cwd):
        raise NotAGitRepoError(f"{cwd} is not inside a git working tree")


def _check_git_result(
    result: subprocess.CompletedProcess[str], args: list[str]
) -> None:
    # 🔵 タスク指示準拠: 非ゼロ終了は GitCommandError として伝搬する。
    if result.returncode != 0:
        raise GitCommandError(
            cmd=["git", *args],
            returncode=result.returncode,
            stderr=result.stderr,
        )
