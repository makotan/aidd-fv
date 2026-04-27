---
id: "008"
title: "conftest に make_git_repo helper と fixture 集約"
status: done
priority: 1
dependencies: ["007"]
estimated_complexity: medium
---

# Task: conftest に make_git_repo helper と fixture 集約

## Goal

`tests/conftest.py` に汎用 `make_git_repo` 純関数と既存互換 fixture (`git_repo`, `tmp_git_repo`) ＋新規 `git_repo_full` fixture を集約し、影響 6 ファイルが共通 API を使えるようにする。POC で得た知見（OBJC env / faulthandler）も恒久化する。

## Interfaces

```python
# tests/conftest.py
from __future__ import annotations

import faulthandler
import os
import platform
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

# 🔵 RCA エビデンス用: 既に 001 で導入済み
faulthandler.enable(file=sys.stderr, all_threads=True)

# 🟡 macOS fork-after-thread 抑制（POC 結果が positive な場合のみ恒久化）
if platform.system() == "Darwin":
    os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")


def make_git_repo(  # 🔵 helper 純関数
    path: Path,
    files: Mapping[str, str] | None = None,
    *,
    initial_commit: bool = True,
    branch: str = "main",
) -> Path:
    """Initialize a git repo at *path* and optionally write *files* + commit.

    Returns the same *path* for chaining.
    """
    env = _git_env()
    subprocess.run(
        ["git", "init", "-b", branch],
        cwd=path, check=True, capture_output=True, env=env,
    )
    if files:
        for rel, body in files.items():
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            (path / rel).write_text(body)
    if initial_commit and files is not None:
        subprocess.run(["git", "add", "."], cwd=path, check=True, capture_output=True, env=env)
        subprocess.run(["git", "commit", "-m", "init"], cwd=path, check=True,
                       capture_output=True, env=env)
    return path


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:                  # 🔵 既存互換
    return make_git_repo(tmp_path, {"file.txt": "initial\n"})


@pytest.fixture
def tmp_git_repo(tmp_path: Path) -> Path:              # 🔵 既存互換
    return make_git_repo(tmp_path, {"README.md": "# tmp\n"})


@pytest.fixture
def git_repo_full(tmp_path: Path) -> Path:             # 🟡 多コミット fixture
    """tree-git-color 等が必要とする ahead/behind / staged / unstaged 状態。"""
    repo = make_git_repo(tmp_path, {"a.txt": "1\n"})
    # 必要なら add コミット / branch 作成 / dirty 化を追加
    return repo
```

> 🔵 既存 `_git_env` / `git_repo` / `tmp_git_repo` のシグネチャは保持。`git_repo_full` の中身は 009 で各テストの要求から抽出して確定。

## Test Strategy

- [ ] `uv run pytest tests/test_git_info_service.py` が pass する（既存 fixture が壊れていないこと）
- [ ] 新規 helper の単体動作: `make_git_repo(tmp_path)` で `.git` ディレクトリが生成される
- [ ] `make_git_repo(tmp_path, {"a.txt": "1"})` で a.txt がコミット済みになる
- [ ] `make_git_repo(tmp_path, {"a.txt": "1"}, initial_commit=False)` で staged 化されない（git status に Untracked が出る）
- [ ] `git_repo_full` fixture を試験的に 1 ファイル (`test_tui_tree_git_color.py`) で使い、既存 `_make_repo_with_changes` と等価な状態が得られる

## Implementation Notes

- 参照すべき既存コード: `tests/conftest.py` の `_git_env`, `git_repo`, `tmp_git_repo`, `tmp_path_factory.mktemp` 周り、および `tests/test_tui_tree_git_color.py` の `_run_git` / `_make_repo_with_changes`
- 実装のヒント: `git_repo_full` の中身は 009 で各テストの要求から抽出して確定する。本タスクでは「最小コミット 1 つ」までで OK
- 注意事項: 既存の autouse `_isolate_user_config` は据え置き。`make_git_repo` は session-scope ではなく function-scope（tmp_path に紐づくため）

## Files

- 新規: なし
- 変更: `tests/conftest.py`
- テスト: 既存テストでスモーク確認（`tests/test_git_info_service.py`）
