"""make_git_repo helper / fixture のスモークテスト。

pytest-subprocess-flakiness/008 で導入する `make_git_repo` 純関数と
`git_repo` / `tmp_git_repo` / `git_repo_full` fixture のスモーク確認。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.conftest import make_git_repo


def test_make_git_repo_creates_dot_git(tmp_path: Path) -> None:
    """🔵 make_git_repo は path に .git を作成し path を返す。"""
    repo = make_git_repo(tmp_path)
    assert (repo / ".git").is_dir()
    assert repo == tmp_path


def test_make_git_repo_initial_commit_with_files(tmp_path: Path) -> None:
    """🔵 files を渡すと書き込まれ、initial_commit=True (default) で commit される。"""
    repo = make_git_repo(tmp_path, {"a.txt": "1\n"})
    assert (repo / "a.txt").read_text() == "1\n"
    result = subprocess.run(
        ["git", "log", "--oneline"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() != ""


def test_make_git_repo_no_initial_commit(tmp_path: Path) -> None:
    """🔵 initial_commit=False では commit されず Untracked のまま残る。"""
    repo = make_git_repo(tmp_path, {"a.txt": "1\n"}, initial_commit=False)
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "?? a.txt" in result.stdout


def test_make_git_repo_nested_path(tmp_path: Path) -> None:
    """🔵 ネストした相対パスでもディレクトリが自動作成される。"""
    repo = make_git_repo(tmp_path, {"sub/inner.txt": "hi\n"})
    assert (repo / "sub" / "inner.txt").read_text() == "hi\n"


def test_git_repo_fixture(git_repo: Path) -> None:
    """🔵 既存互換 git_repo fixture が .git を持つ repo を返す。"""
    assert (git_repo / ".git").is_dir()
    assert (git_repo / "file.txt").read_text() == "initial\n"


def test_tmp_git_repo_fixture(tmp_git_repo: Path) -> None:
    """🔵 既存互換 tmp_git_repo fixture が .git を持つ repo を返す。"""
    assert (tmp_git_repo / ".git").is_dir()
    assert (tmp_git_repo / "hello.py").exists()


def test_git_repo_full_fixture(git_repo_full: Path) -> None:
    """🟡 git_repo_full fixture (009 で詳細化) が初期化済み repo を返す。"""
    assert (git_repo_full / ".git").is_dir()
