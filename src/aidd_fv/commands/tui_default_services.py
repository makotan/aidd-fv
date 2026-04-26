"""TuiApp の既定 FileIO/GitInfo サービス実装を独立モジュール化したもの.

🔵 Intent: 既存の `tui_app.py` 内 inner クラスを単一責務モジュールへ単純移動した
ファイル。振る舞いは変更しない（split-tui-app タスク 001）。
"""

from __future__ import annotations

from pathlib import Path

from aidd_fv.services import file_io as _file_io
from aidd_fv.services import git_info as _git_info
from aidd_fv.services.file_io import FileContent
from aidd_fv.services.git_info import DiffScope, GitStatus


class _DefaultFileIO:
    """🔵 Intent: services.file_io のモジュールレベル関数を FileIOService
    Protocol 互換オブジェクトに包む薄ラッパ。TuiApp の既定実装に使う。"""

    def read_text(self, path: Path) -> FileContent:
        return _file_io.read_text(path)

    def write_text(self, path: Path, content: str, newline: str) -> None:
        _file_io.write_text(path, content, newline)

    def launch_editor(self, path: Path) -> int:
        return _file_io.launch_editor(path)


class _DefaultGitInfo:
    """🔵 Intent: services.git_info のモジュール関数を GitInfoService Protocol
    互換オブジェクトに包む薄ラッパ。TuiApp の既定実装に使う。"""

    def is_git_repo(self, cwd: Path) -> bool:
        return _git_info.is_git_repo(cwd)

    def get_branch(self, cwd: Path) -> str:
        return _git_info.get_branch(cwd)

    def get_status_short(self, cwd: Path) -> str:
        return _git_info.get_status_short(cwd)

    def get_diff(
        self,
        cwd: Path,
        path: Path,
        *,
        scope: DiffScope = "unstaged",
    ) -> str:
        # 🟡 Intent: TASK-010 — DiffView から `scope` keyword 付きで呼ばれる
        # 経路を Protocol に合わせて受け取る。既定値は `unstaged`。
        return _git_info.get_diff(cwd, path, scope=scope)

    def get_status(self, cwd: Path) -> GitStatus:
        return _git_info.get_status(cwd)
