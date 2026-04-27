"""Shared pytest fixtures."""

from __future__ import annotations

import faulthandler
import os
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from aidd_fv.services.ai_agent import AIErrorInfo, ChatTurn, FileContext

# 🔵 SIGSEGV 時に C スタックトレースを stderr に出力（pytest-subprocess-flakiness/001）
faulthandler.enable(file=sys.stderr, all_threads=True)


@pytest.fixture(autouse=True)
def _isolate_user_config(
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 🔵 ユーザー実環境の ~/.config/aidd-fv/config.yaml が
    # right_visible=False などを持っているとテストで AIChatPanel が
    # 非表示の親 (#right) 配下になり RichLog が描画されない。
    # XDG_CONFIG_HOME を tmp に向けて毎テスト独立させる。
    config_root = tmp_path_factory.mktemp("xdg-config")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_root))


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


def make_git_repo(  # 🔵 helper 純関数 (pytest-subprocess-flakiness/008)
    path: Path,
    files: Mapping[str, str] | None = None,
    *,
    initial_commit: bool = True,
    branch: str = "main",
) -> Path:
    """Initialize a git repo at *path* and optionally write *files* + commit.

    Args:
        path: 初期化対象ディレクトリ。
        files: 書き込む {相対パス: 本文} 辞書。None なら何も書かない。
        initial_commit: True なら files を `git add . && git commit` する。
            files が None の場合は何もせず init のみ。
        branch: 初期ブランチ名（既定: "main"）。

    Returns:
        path 自身（チェーン用途）。
    """
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", branch],
        cwd=path,
        check=True,
        capture_output=True,
        env=env,
    )
    if files:
        for rel, body in files.items():
            target = path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
    if initial_commit and files:
        subprocess.run(
            ["git", "add", "."],
            cwd=path,
            check=True,
            capture_output=True,
            env=env,
        )
        subprocess.run(
            ["git", "commit", "-m", "init"],
            cwd=path,
            check=True,
            capture_output=True,
            env=env,
        )
    return path


def run_git(  # 🔵 helper 純関数 (pytest-subprocess-flakiness/001)
    repo: Path,
    *args: str,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    """Run a git command inside *repo* with an isolated environment.

    Args:
        repo: 作業ディレクトリ。
        *args: git に渡す引数 (e.g. "add", ".")。
        check: True なら非ゼロ終了で CalledProcessError を投げる。

    Returns:
        CompletedProcess (stdout / stderr バイト列付き)。
    """
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        capture_output=True,
        env=_git_env(),
    )


def commit_files(  # 🔵 helper 純関数 (pytest-subprocess-flakiness/001)
    repo: Path,
    files: Mapping[str, str],
    message: str = "update",
) -> None:
    """既存 *repo* に *files* を書き込み add+commit する。

    Args:
        repo: 既存の git リポジトリ (init 済み)。
        files: {相対パス: 本文} 辞書。
        message: コミットメッセージ (既定: "update")。
    """
    for rel, body in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", message)


def add_worktree(  # 🔵 helper 純関数 (pytest-subprocess-flakiness/001)
    repo: Path,
    branch: str,
    worktree_path: Path,
) -> None:
    """`git worktree add -b <branch> <worktree_path>` を *repo* で実行する薄いラッパ."""
    run_git(repo, "worktree", "add", "-b", branch, str(worktree_path))


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """🔵 既存互換: file.txt を 1 個コミット済みの repo を返す。"""
    return make_git_repo(tmp_path, {"file.txt": "initial\n"})


@pytest.fixture
def non_git_dir(tmp_path: Path) -> Path:
    """Plain tmp_path without git init."""
    return tmp_path


@pytest.fixture
def tmp_git_repo(tmp_path: Path) -> Path:
    """🔵 TASK-014: E2E 用 git 初期化 fixture.

    - `hello.py` を初期コミット
    - `hello.py` に未コミットの変更を加えた状態で返す
    """
    repo = make_git_repo(tmp_path, {"hello.py": "print('hello')\n"})
    # 🔵 Intent: 未コミット変更を加えて diff が出る状態にする。
    (repo / "hello.py").write_text("print('hello')\nprint('world')\n", encoding="utf-8")
    return repo


@pytest.fixture
def git_repo_full(tmp_path: Path) -> Path:
    """🟡 多コミット fixture (pytest-subprocess-flakiness/009 で詳細化予定).

    現状は make_git_repo の最小構成 (a.txt 1 ファイル init コミット) を返す。
    test_tui_tree_git_color.py 等が必要とする ahead/behind / staged / unstaged
    状態は 009 タスクで段階的に追加する。
    """
    return make_git_repo(tmp_path, {"a.txt": "1\n"})


@dataclass
class FakeAIAgent:
    """🔵 TASK-014: AIAgent Protocol 互換のテスト用ダブル.

    `last_call` で直近の呼出引数を記録し、`history` に ChatTurn を append する。
    `sleep_seconds` で擬似遅延を再現できる。
    """

    response: str = "fake-response"
    sleep_seconds: float = 0.0
    _history: list[ChatTurn] = field(default_factory=list)
    last_call: dict[str, Any] | None = None
    chat_calls: list[dict[str, Any]] = field(default_factory=list)
    # 🔵 TASK-009: AIChatPanel.on_mount が agent.last_error を参照するため追加。
    _last_error: AIErrorInfo | None = None

    @property
    def model(self) -> str:
        return "fake/model"

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

    @property
    def last_error(self) -> AIErrorInfo | None:
        return self._last_error

    def chat(
        self,
        message: str,
        *,
        file_context: FileContext | None = None,
        diff_context: str | None = None,
    ) -> str:
        call = {
            "message": message,
            "file_context": file_context,
            "diff_context": diff_context,
        }
        self.last_call = call
        self.chat_calls.append(call)
        if self.sleep_seconds:
            time.sleep(self.sleep_seconds)
        self._history.append(ChatTurn(role="user", text=message))
        self._history.append(ChatTurn(role="assistant", text=self.response))
        return self.response


@pytest.fixture
def fake_ai_agent() -> FakeAIAgent:
    """🔵 TASK-014: 既定設定の FakeAIAgent インスタンス."""
    return FakeAIAgent()
