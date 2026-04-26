"""Shared pytest fixtures."""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from aidd_fv.services.ai_agent import ChatTurn, FileContext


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


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """Initialize a git repo at tmp_path with one committed file."""
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    file_path = tmp_path / "file.txt"
    file_path.write_text("initial\n")
    subprocess.run(
        ["git", "add", "file.txt"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    return tmp_path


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
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    target = tmp_path / "hello.py"
    target.write_text("print('hello')\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "hello.py"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        env=env,
    )
    # 🔵 Intent: 未コミット変更を加えて diff が出る状態にする。
    target.write_text("print('hello')\nprint('world')\n", encoding="utf-8")
    return tmp_path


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

    @property
    def model(self) -> str:
        return "fake/model"

    @property
    def history(self) -> list[ChatTurn]:
        return self._history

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
