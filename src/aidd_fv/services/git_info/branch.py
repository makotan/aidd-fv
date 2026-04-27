"""Branch / status_short / diff queries and the GitInfoService Protocol.

🔵 Intent: 旧 git_info.py の「ブランチ・短ステータス・diff・束ねた GitStatus」を
分離。UI 層が依存する Protocol も同居させる。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from aidd_fv.services.git_info.runner import (
    _check_git_result,
    _ensure_git_repo,
    _run_git,
)

# 🔵 タスク指示準拠: detached HEAD のときに get_branch が返すマーカー文字列。
DETACHED_MARKER = "(detached)"

# 🔵 PRD §FR-01 / §5.3: get_diff の対象スコープ。
# unstaged → working tree vs index、
# staged → index vs HEAD、
# head → working tree vs HEAD。
DiffScope = Literal["unstaged", "staged", "head"]

# 🔵 NFR-S1: shell=False の argv 渡しを徹底するため、scope → 固定 argv プレフィックス
# のマッピング表を保持し、ユーザー入力を直接 argv に流さない。`--` 以降の path のみ
# 動的に組み立てる。
_DIFF_SCOPE_ARGS: dict[DiffScope, tuple[str, ...]] = {
    "unstaged": ("diff",),
    "staged": ("diff", "--cached"),
    "head": ("diff", "HEAD"),
}


@dataclass(frozen=True)
class GitStatus:
    """Snapshot of branch name and short status output."""

    branch: str
    status_short: str


class GitInfoService(Protocol):
    """Protocol for the git info service used by UI layer."""

    def is_git_repo(self, cwd: Path) -> bool: ...
    def get_branch(self, cwd: Path) -> str: ...
    def get_status_short(self, cwd: Path) -> str: ...
    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str: ...
    def get_status(self, cwd: Path) -> GitStatus: ...


def get_branch(cwd: Path) -> str:
    # 🔵 タスク指示準拠: branch --show-current が空なら detached HEAD と見なす。
    _ensure_git_repo(cwd)
    args = ["branch", "--show-current"]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    branch = result.stdout.rstrip("\n")
    if branch == "":
        return DETACHED_MARKER
    return branch


def get_status_short(cwd: Path) -> str:
    # 🔵 タスク指示準拠: status -s を返し、末尾改行を除去して clean = "" にする。
    _ensure_git_repo(cwd)
    args = ["status", "-s"]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    return result.stdout.rstrip("\n")


def get_diff(
    cwd: Path,
    path: Path,
    *,
    scope: DiffScope = "unstaged",
) -> str:
    # 🔵 PRD §FR-01: scope に応じて 3 種の diff (unstaged / staged / head) を返す。
    # 🔵 NFR-S1: argv プレフィックスは固定表 (_DIFF_SCOPE_ARGS) から引き、
    # path のみ str(path) で末尾に追加する。変更なしは空文字。
    _ensure_git_repo(cwd)
    args = [*_DIFF_SCOPE_ARGS[scope], "--", str(path)]
    result = _run_git(cwd, args)
    _check_git_result(result, args)
    return result.stdout.rstrip("\n")


def get_status(cwd: Path) -> GitStatus:
    # 🔵 タスク指示準拠: branch と status_short を束ねた GitStatus を返す。
    _ensure_git_repo(cwd)
    return GitStatus(
        branch=get_branch(cwd),
        status_short=get_status_short(cwd),
    )
