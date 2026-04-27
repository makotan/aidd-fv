"""Read-only wrapper around the `git` subprocess for branch/status/diff info.

旧 ``git_info.py`` (707 行) を責務別サブモジュールに分割した package。

| 責務                                  | submodule        |
|---------------------------------------|------------------|
| subprocess 起動 + 例外 + repo 判定    | runner.py        |
| branch / status_short / diff / 束ね型 | branch.py        |
| StatusCode 語彙と表示テーブル         | status_code.py   |
| porcelain v1 -z 解析 / 変更ファイル   | status_map.py    |
| worktree 列挙 / 種別判定              | worktree.py      |
| diff hunk header 解析 / 行ごと変更    | diff_hunks.py    |

互換性のため旧 ``aidd_fv.services.git_info`` 直下で参照されていた公開 API と、
テストで monkeypatch 対象になっていた private シンボル ``_parse_diff_hunks``
を含めて re-export する。
"""

from __future__ import annotations

# 🔵 Intent: 旧モジュールが ``import subprocess`` していたため、
# ``aidd_fv.services.git_info.subprocess.run`` を monkeypatch するテスト互換のため
# subprocess を package 名前空間に露出させる。
import subprocess as subprocess  # noqa: F401

from aidd_fv.services.git_info.branch import (
    DETACHED_MARKER,
    DiffScope,
    GitInfoService,
    GitStatus,
    get_branch,
    get_diff,
    get_status,
    get_status_short,
)

# 🔵 _parse_diff_hunks はテストが直接 import するため公開 API として再公開する。
from aidd_fv.services.git_info.diff_hunks import (
    ChangeKind,
    _parse_diff_hunks as _parse_diff_hunks,
    get_changed_lines,
)
from aidd_fv.services.git_info.runner import (
    GitCommandError,
    GitError,
    NotAGitRepoError,
    is_git_repo,
)
from aidd_fv.services.git_info.status_code import (
    STATUS_CODE_COLOR,
    STATUS_DISPLAY_SYMBOL,
    StatusCode,
)
from aidd_fv.services.git_info.status_map import (
    ChangedFile,
    compute_dirty_dirs,
    get_status_map,
    list_changed_files,
)
from aidd_fv.services.git_info.worktree import (
    WORKTREE_ICON_LINKED,
    WORKTREE_ICON_MAIN,
    Worktree,
    WorktreeKind,
    get_worktree_kind,
    list_worktrees,
)

__all__ = [
    # constants
    "DETACHED_MARKER",
    "STATUS_CODE_COLOR",
    "STATUS_DISPLAY_SYMBOL",
    "WORKTREE_ICON_LINKED",
    "WORKTREE_ICON_MAIN",
    # types
    "ChangeKind",
    "ChangedFile",
    "DiffScope",
    "GitCommandError",
    "GitError",
    "GitInfoService",
    "GitStatus",
    "NotAGitRepoError",
    "StatusCode",
    "Worktree",
    "WorktreeKind",
    # functions
    "compute_dirty_dirs",
    "get_branch",
    "get_changed_lines",
    "get_diff",
    "get_status",
    "get_status_map",
    "get_status_short",
    "get_worktree_kind",
    "is_git_repo",
    "list_changed_files",
    "list_worktrees",
]
