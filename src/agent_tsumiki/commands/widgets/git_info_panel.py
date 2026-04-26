"""GitInfoPanel: Right-top widget showing branch and short status (TASK-009).

🔵 Intent: 右上ペインで `git_info.get_status` の結果（branch + status -s）を
表示する。`Ctrl+G` と FileViewPane.Saved 受信時に refresh_status が呼ばれる。
"""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.widgets import Static

from agent_tsumiki.services.git_info import (
    GitInfoService,
    GitStatus,
    NotAGitRepoError,
)


class GitInfoPanel(Static):
    """🔵 Intent: branch と `git status -s` を縦に整形して表示する Static。

    非 git ディレクトリでは `(not a git repo)` を dim 表示する。
    """

    def __init__(
        self,
        *,
        git: GitInfoService,
        cwd: Path,
        id: str | None = None,
    ) -> None:
        # 🔵 Intent: GitInfoService を DI 受領し、テスト時 FakeGitInfo に差し替え可能。
        super().__init__(id=id)
        self._git = git
        self._cwd = cwd

    # 🔵 Intent: マウント直後に初回 status を表示する。
    def on_mount(self) -> None:
        self.refresh_status()

    # 🔵 Intent: get_status → 整形 → update。NotAGitRepoError は (not a git repo)。
    def refresh_status(self) -> None:
        try:
            status: GitStatus = self._git.get_status(self._cwd)
        except NotAGitRepoError:
            self.update(Text("(not a git repo)", style="dim"))
            return
        self.update(self._format(status))

    @staticmethod
    def _format(status: GitStatus) -> Text:
        # 🔵 Intent: branch を太字で表示し、status_short が空でなければ改行で続ける。
        text = Text()
        text.append(status.branch, style="bold")
        if status.status_short:
            text.append("\n")
            text.append(status.status_short)
        return text
