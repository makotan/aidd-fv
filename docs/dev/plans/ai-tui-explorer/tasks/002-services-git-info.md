---
id: "002"
title: "services/git_info を実装"
status: done
	priority: 1
dependencies: ["001"]
estimated_complexity: medium
---

# Task: services/git_info を実装

## Goal

`git` サブプロセスの読み取り専用ラッパとして、ブランチ取得・短縮 status・diff 取得・git リポジトリ判定を行う `services/git_info.py` を実装する。UI 層は Protocol を介してこれを利用する。

## Interfaces

```python
# src/agent_tsumiki/services/git_info.py
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class GitError(Exception):                                  # 🔵 既存パターン準拠
    """Base for git service errors."""


class NotAGitRepoError(GitError):                           # 🔵 FR-005 / FR-201
    """target path is not inside a git working tree."""


class GitCommandError(GitError):                            # 🔵
    def __init__(self, cmd: list[str], returncode: int, stderr: str) -> None:
        super().__init__(f"git {' '.join(cmd)} failed: {stderr}")
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr


@dataclass(frozen=True)
class GitStatus:                                            # 🔵
    branch: str            # "main" / "(detached)"
    status_short: str      # raw `git status -s` (空文字 = clean)


class GitInfoService(Protocol):                             # 🔵
    def is_git_repo(self, cwd: Path) -> bool: ...
    def get_branch(self, cwd: Path) -> str: ...
    def get_status_short(self, cwd: Path) -> str: ...
    def get_diff(self, cwd: Path, path: Path) -> str: ...
    def get_status(self, cwd: Path) -> GitStatus: ...


def is_git_repo(cwd: Path) -> bool: ...                     # 🔵 rev-parse --is-inside-work-tree
def get_branch(cwd: Path) -> str: ...                       # 🔵 branch --show-current → "(detached)" fallback
def get_status_short(cwd: Path) -> str: ...                 # 🔵 status -s
def get_diff(cwd: Path, path: Path) -> str: ...             # 🔵 diff -- <path>（unstaged）
def get_status(cwd: Path) -> GitStatus: ...                 # 🔵 上記 2 つを束ねて返す
```

実装方針（信号機 🔵）:
- `subprocess.run([...], cwd=cwd, capture_output=True, text=True, check=False)` を使う。`shell=False`。
- 非 git は `rev-parse --is-inside-work-tree` の returncode != 0 で判定。`is_git_repo` のみは例外を投げない。
- `get_branch` / `get_status_short` / `get_diff` / `get_status` は非 git で `NotAGitRepoError` を投げる。
- detached HEAD（`branch --show-current` が空文字）は `"(detached)"` を返す。
- `get_diff` は変更なしで空文字を返す（呼び出し側で `No changes` 表示）。

## Test Strategy

- [ ] `tmp_path` に `git init` した fixture で `is_git_repo()` が True
- [ ] 同 fixture で `get_branch()` が初期ブランチ名（`init.defaultBranch` 設定または `master`/`main`）を返す
- [ ] コミット後・変更なしで `get_status_short()` が空文字
- [ ] ファイル変更後 `get_status_short()` が `" M file.txt"` 形式の行を含む
- [ ] 変更ファイルに対し `get_diff(cwd, path)` が `+`/`-` を含む文字列を返す
- [ ] 未変更ファイルに対し `get_diff(cwd, path)` が空文字を返す
- [ ] 非 git ディレクトリ（`tmp_path` のみ）で `is_git_repo()` False、`get_branch()` で `NotAGitRepoError`
- [ ] `git` 不在環境のシミュレーション（PATH を空に）で `GitCommandError`（🟡）
- [ ] detached HEAD 状態で `get_branch()` が `"(detached)"` を返す（🟡）

## Implementation Notes

- 既存パターン: 現状サービス層は無い。`subprocess` のみで完結させ、外部ライブラリ（`gitpython` 等）には依存しない。
- セキュリティ: 引数は **常に argv のリストで渡す**（FR-405, NFR-103）。`shell=True` 禁止。
- パフォーマンス: 大規模リポ対応で `@work(thread=True)` 化は呼び出し側（widget）に委ねる。サービス自体は同期 API。
- テストの fixture は `tmp_path` に `subprocess.run(["git", "init"], cwd=tmp_path, check=True)` を使う共通ヘルパを `tests/conftest.py` に置くと再利用しやすい。
- `git status -s` の出力末尾に改行があるので `rstrip("\n")` で揃えるか、生のまま返すかをテストで明確にする（推奨: rstrip）。

## Files

- 新規: `src/agent_tsumiki/services/git_info.py`
- 新規: `tests/test_git_info_service.py`
- 変更: `tests/conftest.py`（fixture 追加。新規でも可）

## 関連要件

- FR-005, FR-104, FR-107, FR-201, FR-405
- NFR-103
- AC-007, AC-012, AC-016, AC-024
